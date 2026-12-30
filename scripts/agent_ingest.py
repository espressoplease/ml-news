#!/usr/bin/env python3
"""Agent-friendly daily research & ingest CLI for mlnews.fyi.

Designed for autonomous daily research agents (or scheduled cron jobs) to:
  1. Check telemetry freshness and DB health (`status --json`)
  2. Run live API/HTML syncs (`sync --json`)
  3. Surface today's biggest eval takeovers, traffic spikes, new releases & HF papers (`detect-movers --json`)
  4. Ingest validated stories + SmallDocs explainer links into Sharc's live inbox (`ingest-story`)
  5. Fallback-override OpenRouter traffic snapshots if public endpoints change (`ingest-traffic`)
  6. Record newly announced model benchmark scores (`ingest-eval-score`)
  7. Register new AI lab brand SVGs (`ingest-logo`)
"""
from __future__ import annotations

import argparse
import datetime
import email.utils
import html as _html
import json
import os
import re
import shutil
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import ml_service  # noqa: E402
from eval_explainers import BENCHMARK_CATALOG  # noqa: E402

INBOX_DIR = ROOT / "arc/news/inbox"
LOGOS_DIR = ROOT / "static/logos"
CATALOG_BY_SLUG = {b["slug"]: b for b in BENCHMARK_CATALOG}


def _print(obj: Any, as_json: bool = True) -> None:
    if as_json:
        print(json.dumps(obj, indent=2, ensure_ascii=False))
    else:
        print(obj)


STOPWORDS = {
    "about", "after", "again", "against", "almost", "also", "among", "another", "around", "because",
    "before", "being", "between", "could", "during", "every", "first", "found", "from", "global",
    "great", "have", "into", "just", "like", "make", "many", "model", "models", "more", "most", "much",
    "must", "news", "next", "only", "other", "over", "paper", "report", "reports", "says", "should",
    "since", "some", "still", "such", "than", "that", "their", "them", "then", "there", "these", "they",
    "this", "those", "through", "today", "under", "update", "very", "what", "when", "where", "which",
    "while", "will", "with", "would", "year", "years",
}
PAYWALL_DOMAINS = {
    "wsj.com", "ft.com", "bloomberg.com", "barrons.com", "theinformation.com",
    "economist.com", "seekingalpha.com", "nytimes.com", "businessinsider.com",
}
GENERIC_PATHS = {
    "", "/", "/news", "/blog", "/blogs", "/research", "/insights", "/papers",
    "/index.html", "/en", "/en-us", "/us", "/home",
}
_ARXIV_RE = re.compile(r"(?:arxiv\.org/(?:abs|pdf|html)/|huggingface\.co/papers/)(\d{4}\.\d{4,5})(?:v\d+)?", re.I)


def _valid_http_url(url: str) -> bool:
    u = (url or "").strip()
    return u.startswith("https://") or u.startswith("http://")


def _canonicalize_url(raw_url: str) -> str:
    try:
        p = urllib.parse.urlsplit(raw_url.strip())
        qs = [
            (k, v) for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True)
            if not re.match(r"^(utm_|fbclid|gclid|mc_cid|mc_eid|oc|yclid|spm|si)$", k, re.I)
        ]
        # Preserve YouTube ?v= and other meaningful params, strip tracking junk
        clean_q = urllib.parse.urlencode(qs)
        return urllib.parse.urlunsplit((p.scheme, p.netloc, p.path, clean_q, p.fragment))
    except Exception:
        return raw_url.strip()


def _extract_arxiv_id(url: str) -> str:
    m = _ARXIV_RE.search(url or "")
    return m.group(1) if m else ""


def _host_of(url: str) -> str:
    try:
        h = (urllib.parse.urlsplit(url).hostname or "").lower()
        return h[4:] if h.startswith("www.") else h
    except Exception:
        return ""


def _is_paywalled(url: str) -> bool:
    h = _host_of(url)
    return any(h == d or h.endswith("." + d) for d in PAYWALL_DOMAINS)


def _is_bare_homepage(url: str) -> bool:
    try:
        p = urllib.parse.urlsplit(url)
        path = p.path.rstrip("/").lower()
        return (path in GENERIC_PATHS) and not p.query
    except Exception:
        return True


def _significant_words(text: str) -> list[str]:
    words = re.split(r"[^a-z0-9]+", (text or "").lower())
    seen: list[str] = []
    for w in words:
        if len(w) >= 4 and w not in STOPWORDS and not re.fullmatch(r"\d{4}", w):
            if w not in seen:
                seen.append(w)
    return seen


def _clean_headline(title: str) -> str:
    t = " ".join((title or "").split()).strip()
    # Strip trailing boilerplate publisher suffixes when headline is already descriptive
    t = re.sub(r"\s*[\|\-–—]\s*(?:YouTube|Substack|Medium|TechCrunch|VentureBeat|Hugging Face)\s*$", "", t, flags=re.I)
    return t.strip()


def _parse_date_to_age(raw: str) -> tuple[str, int] | None:
    if not raw:
        return None
    s = raw.strip()
    dt = None
    m = re.search(r"(20\d{2})[-/](0[1-9]|1[0-2])[-/](0[1-9]|[12]\d|3[01])", s)
    if m:
        try:
            dt = datetime.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), tzinfo=datetime.timezone.utc)
        except Exception:
            dt = None
    if dt is None:
        try:
            dt = email.utils.parsedate_to_datetime(s)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=datetime.timezone.utc)
        except Exception:
            dt = None
    if dt is None:
        return None
    now = datetime.datetime.now(datetime.timezone.utc)
    if dt.year < 1995 or dt > now + datetime.timedelta(days=3):
        return None
    return dt.date().isoformat(), max(0, int((now - dt).total_seconds() // 86400))


def _extract_published_date(body: str, url: str) -> tuple[str, int] | None:
    m_ax = re.search(r"arxiv\.org/(?:abs|pdf)/(\d{2})(\d{2})\.\d+", url, re.I)
    if m_ax:
        yy, mm = int(m_ax.group(1)), int(m_ax.group(2))
        if 1 <= mm <= 12:
            parsed = _parse_date_to_age(f"{2000 + yy}-{mm:02d}-15")
            if parsed:
                return parsed
    if body:
        for pat in (
            r'<meta[^>]+(?:property|name)=["\'](?:article:published_time|og:published_time|pubdate|publishdate|publication_date|citation_publication_date|citation_date|dc\.date\.issued|date)["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\'](?:article:published_time|og:published_time|pubdate|publishdate|publication_date|citation_publication_date|citation_date|dc\.date\.issued|date)["\']',
            r'"datePublished"\s*:\s*"([^"]+)"',
            r'<time[^>]+datetime=["\']([^"\']+)["\']',
        ):
            m = re.search(pat, body, re.I)
            if m:
                parsed = _parse_date_to_age(m.group(1))
                if parsed:
                    return parsed
    m_url = re.search(r"/(20\d{2})/(0[1-9]|1[0-2])/(0[1-9]|[12]\d|3[01])(?:/|$|-)", url)
    if m_url:
        return _parse_date_to_age(f"{m_url.group(1)}-{m_url.group(2)}-{m_url.group(3)}")
    return None


def _verify_article_url(
    url: str,
    title: str,
    skip_verify: bool = False,
    max_age_days: int = 14,
    allow_timeless: bool = False,
) -> tuple[bool, str, str, bool]:
    """Code-enforced prod quality + freshness gate (matching Trader News & Venture News importers):
    resolves redirects, checks HTTP status, blocks hard paywalls / Google News wrappers /
    bare homepages / soft-404s, checks page title overlap, and enforces published-date freshness
    (allowing rare timeless technical/niche items only when explicitly flagged).
    Returns (ok, final_url, reason, used_timeless).
    """
    canon = _canonicalize_url(url)
    host = _host_of(canon)
    if host == "news.google.com" or "news.google.com/rss/" in canon.lower():
        return False, canon, "google-news-wrapper", False
    if _is_paywalled(canon):
        return False, canon, f"hard-paywall({host})", False
    if _is_bare_homepage(canon):
        return False, canon, "bare-homepage", False
    if skip_verify:
        return True, canon, "ok(skip-verify)", False

    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/pdf,*/*;q=0.8",
    }
    try:
        req = urllib.request.Request(canon, headers=headers)
        with urllib.request.urlopen(req, timeout=11) as resp:
            status = getattr(resp, "status", 200) or 200
            final_url = _canonicalize_url(resp.geturl() or canon)
            ct = (resp.headers.get("Content-Type") or "").lower()
            body = resp.read(56000).decode("utf-8", errors="ignore") if "html" in ct else ""
    except urllib.error.HTTPError as e:
        code = int(getattr(e, "code", 0) or 0)
        final_url = _canonicalize_url(getattr(e, "url", "") or canon)
        if code in (401, 403, 429):
            segs = [s for s in urllib.parse.urlsplit(final_url).path.split("/") if s]
            deep = len(segs) >= 2 or (bool(segs) and len(segs[0]) >= 14)
            return (True, final_url, f"ok(bot-wall-{code})") if deep else (False, final_url, f"http-{code}-shallow")
        return False, final_url, f"http-{code}"
    except Exception as e:
        return False, canon, f"fetch-error({type(e).__name__})"

    if status in (404, 410) or status >= 500:
        return False, final_url, f"http-{status}", False
    if _is_paywalled(final_url):
        return False, final_url, f"redirected-paywall({_host_of(final_url)})", False
    if _is_bare_homepage(final_url):
        return False, final_url, "redirected-to-homepage", False

    if body:
        t_m = re.search(r"<title[^>]*>([\s\S]*?)</title>", body, re.I)
        og_m = (
            re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']', body, re.I)
            or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:title["\']', body, re.I)
        )
        h1_m = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", body, re.I)
        raw_title = (t_m.group(1) if t_m else "").strip()
        page_meta = _html.unescape(re.sub(r"<[^>]+>", " ", " ".join([
            raw_title,
            og_m.group(1) if og_m else "",
            h1_m.group(1) if h1_m else "",
        ]))).lower()
        if re.search(r"\b(page not found|404 not found|error 404|not found\s*\||domain for sale|buy this domain)\b", page_meta):
            return False, final_url, "soft-404-or-parked", False
        is_challenge = bool(re.search(r"\b(just a moment|access denied|attention required|verify you are human|robot check)\b", page_meta))
        if not is_challenge and len(page_meta.strip()) > 8:
            wanted = _significant_words(title)
            hits = [w for w in wanted if w in page_meta]
            if len(wanted) >= 2 and not hits:
                return False, final_url, f"title-mismatch(page={raw_title[:64]!r})", False
        pub = _extract_published_date(body, final_url)
        if pub and pub[1] > max_age_days:
            if not allow_timeless:
                return False, final_url, f"stale-article(published={pub[0]}, age={pub[1]}d > max={max_age_days}d)", False
            return True, final_url, f"ok(timeless published={pub[0]})", True

    return True, final_url, "ok", False


def _fetch_live_articles() -> list[dict[str, Any]]:
    port = int(os.environ.get("PORT", os.environ.get("ML_ARC_PORT", "8082")))
    url = f"http://127.0.0.1:{port}/articles.json?limit=250"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "mlnews-agent/1.0"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            if isinstance(data.get("articles"), list):
                return data["articles"]
    except Exception:
        pass
    return []


def _existing_index() -> tuple[set[str], set[str], set[str]]:
    """Return (known_urls, known_titles, known_arxiv_ids) from live server + backlog files."""
    urls: set[str] = set()
    titles: set[str] = set()
    arxivs: set[str] = set()
    for a in _fetch_live_articles():
        u = _canonicalize_url(str(a.get("url") or "")).rstrip("/").lower()
        t = " ".join(str(a.get("title") or "").lower().split())
        if u:
            urls.add(u)
            aid = _extract_arxiv_id(u)
            if aid:
                arxivs.add(aid)
        if t:
            titles.add(t)
    for fn in ("backlog-published", "backlog"):
        p = ROOT / "arc/news" / fn
        if not p.exists():
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
            for m in re.findall(r'https?://[^\s"()<>]+', txt):
                cu = _canonicalize_url(m).rstrip("/").lower()
                urls.add(cu)
                aid = _extract_arxiv_id(cu)
                if aid:
                    arxivs.add(aid)
        except Exception:
            pass
    return urls, titles, arxivs


def _existing_urls() -> set[str]:
    return _existing_index()[0]


def cmd_status(args: argparse.Namespace) -> int:
    with ml_service.connect(ml_service.DB_PATH) as conn:
        meta = {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM sync_meta").fetchall()}
        eval_cnt = conn.execute("SELECT COUNT(DISTINCT eval_slug) FROM eval_entries").fetchone()[0]
        row_cnt = conn.execute("SELECT COUNT(*) FROM eval_entries").fetchone()[0]
        or_cnt = conn.execute("SELECT COUNT(*) FROM openrouter_models").fetchone()[0]
        ev_cnt = conn.execute("SELECT COUNT(*) FROM eval_events").fetchone()[0]
        latest_ev = conn.execute("SELECT event_date, eval_name, model_name, summary FROM eval_events ORDER BY event_date DESC LIMIT 1").fetchone()
        tr_row = conn.execute("SELECT payload_json, updated_at FROM openrouter_traffic WHERE key = 'latest'").fetchone()

    traffic_info: dict[str, Any] = {"present": False}
    if tr_row:
        tp = json.loads(tr_row["payload_json"])
        charts = tp.get("charts") or {}
        top_m = (tp.get("topModels") or [{}])[0]
        traffic_info = {
            "present": True,
            "asOfDate": tp.get("asOfDate"),
            "weeksTracked": len((charts.get("tokens") or {}).get("dates") or []),
            "topModel": top_m.get("name"),
            "topModelTokens": top_m.get("totalTokensDisplay"),
            "weeklyTop20Tokens": (tp.get("summary") or {}).get("totalTokensDisplay"),
            "appsTracked": len(tp.get("topApps") or []),
        }

    pending_inbox = len(list(INBOX_DIR.glob("*.json"))) if INBOX_DIR.exists() else 0
    logos_count = len(list(LOGOS_DIR.glob("*.svg"))) if LOGOS_DIR.exists() else 0

    out = {
        "ok": True,
        "dbPath": str(ml_service.DB_PATH),
        "syncMeta": meta,
        "counts": {
            "evals": eval_cnt,
            "evalRows": row_cnt,
            "evalEvents": ev_cnt,
            "openrouterModels": or_cnt,
            "labLogos": logos_count,
            "pendingInboxBatches": pending_inbox,
        },
        "latestEvalMove": dict(latest_ev) if latest_ev else None,
        "traffic": traffic_info,
    }
    _print(out, as_json=True)
    return 0


def cmd_sync(args: argparse.Namespace) -> int:
    with ml_service.connect(ml_service.DB_PATH) as conn:
        r_epoch = ml_service.sync_epoch_benchmarks(conn, force_download=args.force)
        r_or = ml_service.sync_openrouter_models(conn)
        r_traffic = ml_service.sync_openrouter_traffic(conn)
    out = {
        "ok": bool(r_epoch.get("ok") and r_or.get("ok") and r_traffic.get("ok")),
        "epoch": r_epoch,
        "openrouterModels": r_or,
        "openrouterTraffic": r_traffic,
    }
    _print(out, as_json=True)
    return 0 if out["ok"] else 1


def cmd_detect_movers(args: argparse.Namespace) -> int:
    cutoff = (datetime.date.today() - datetime.timedelta(days=args.days)).isoformat()
    known_urls = _existing_urls()

    with ml_service.connect(ml_service.DB_PATH) as conn:
        eval_moves = [
            dict(r)
            for r in conn.execute(
                """SELECT event_date, event_type, eval_slug, eval_name, model_name, provider, score, delta, summary
                   FROM eval_events WHERE event_date >= ? ORDER BY event_date DESC, abs(delta) DESC LIMIT 12""",
                (cutoff,),
            ).fetchall()
        ]
        new_releases = [
            {
                "id": r["id"],
                "name": r["name"],
                "provider": r["provider"],
                "createdDate": r["created_date"],
                "isOpen": bool(r["is_open"]),
                "contextLength": r["context_length"],
                "blendedPrice": round(r["blended_price_1m"], 2),
                "tags": json.loads(r["tags_json"] or "[]"),
                "description": r["description"],
            }
            for r in conn.execute(
                """SELECT * FROM openrouter_models WHERE created_date >= ? ORDER BY created_ts DESC LIMIT 12""",
                (cutoff,),
            ).fetchall()
        ]
        tr_row = conn.execute("SELECT payload_json FROM openrouter_traffic WHERE key = 'latest'").fetchone()

    traffic_spikes = []
    if tr_row:
        tp = json.loads(tr_row["payload_json"])
        for m in tp.get("topModels") or []:
            chg = m.get("changePct")
            if chg is None or chg >= 10.0:
                traffic_spikes.append({
                    "rank": m.get("rank"),
                    "name": m.get("name"),
                    "provider": m.get("provider"),
                    "weeklyTokens": m.get("totalTokensDisplay"),
                    "changePct": chg,
                    "isNew": chg is None,
                    "href": m.get("href"),
                })

    # Fetch fresh Hugging Face Daily Papers not yet in our feed
    fresh_papers = []
    if not args.skip_hf:
        try:
            req = urllib.request.Request(
                "https://huggingface.co/api/daily_papers?limit=15",
                headers={"User-Agent": "mlnews-agent/1.0"},
            )
            with urllib.request.urlopen(req, timeout=12) as resp:
                items = json.loads(resp.read().decode("utf-8"))
            for entry in items:
                paper = entry.get("paper") or {}
                pid = (paper.get("id") or "").strip()
                title = " ".join(((paper.get("title") or entry.get("title") or "").strip()).split())
                url = f"https://arxiv.org/abs/{pid}" if pid else ""
                if not pid or not title or url.lower() in known_urls:
                    continue
                fresh_papers.append({
                    "arxivId": pid,
                    "title": title,
                    "url": url,
                    "upvotes": paper.get("upvotes") or 0,
                    "summary": (paper.get("summary") or "")[:240],
                })
                if len(fresh_papers) >= 8:
                    break
        except Exception as e:
            fresh_papers = [{"error": str(e)}]

    # Fetch fresh ML Podcasts & ML Education articles/courses from curated RSS feeds
    import xml.etree.ElementTree as _ET

    def _poll_rss(feeds: list[tuple[str, str]], per_feed: int = 3, max_total: int = 8, max_age_days: int = 10) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for source_name, feed_url in feeds:
            try:
                req = urllib.request.Request(feed_url, headers={"User-Agent": "mlnews-agent/1.0"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    root = _ET.fromstring(resp.read())
                taken = 0
                nodes = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
                for it in nodes:
                    t = " ".join((it.findtext("title") or it.findtext("{http://www.w3.org/2005/Atom}title") or "").split())
                    l = (it.findtext("link") or "").strip()
                    if not l:
                        lk = it.find("{http://www.w3.org/2005/Atom}link")
                        if lk is not None:
                            l = (lk.attrib.get("href") or "").strip()
                    raw_pub = (
                        it.findtext("pubDate")
                        or it.findtext("{http://www.w3.org/2005/Atom}published")
                        or it.findtext("{http://www.w3.org/2005/Atom}updated")
                        or ""
                    ).strip()
                    parsed_pub = _parse_date_to_age(raw_pub)
                    if parsed_pub and parsed_pub[1] > max_age_days:
                        continue
                    if not t or not l or not l.startswith("http") or l.rstrip("/").lower() in known_urls:
                        continue
                    out.append({
                        "source": source_name,
                        "title": t,
                        "url": l,
                        "pubDate": raw_pub,
                        "publishedDate": parsed_pub[0] if parsed_pub else "",
                        "ageDays": parsed_pub[1] if parsed_pub else None,
                    })
                    taken += 1
                    if taken >= per_feed or len(out) >= max_total:
                        break
            except Exception:
                continue
            if len(out) >= max_total:
                break
        out.sort(key=lambda x: (x.get("ageDays") is None, x.get("ageDays") if x.get("ageDays") is not None else 999))
        return out

    fresh_podcasts = [] if args.skip_hf else _poll_rss([
        ("Dwarkesh Podcast", "https://api.substack.com/feed/podcast/69345.rss"),
        ("Latent Space", "https://podcast.latent.space/eng.xml"),
        ("Machine Learning Street Talk", "https://anchor.fm/s/1e4a0eac/podcast/rss"),
    ], max_age_days=14)
    fresh_education = [] if args.skip_hf else _poll_rss([
        ("Ahead of AI", "https://magazine.sebastianraschka.com/feed"),
        ("Lil'Log", "https://lilianweng.github.io/index.xml"),
    ], max_age_days=21)
    fresh_opinions = [] if args.skip_hf else _poll_rss([
        ("arg min", "https://www.argmin.net/feed"),
        ("Francis Bach", "https://francisbach.com/feed/"),
        ("Rodney Brooks", "https://rodneybrooks.com/feed/"),
        ("AI Snake Oil", "https://www.aisnakeoil.com/feed"),
        ("BAIR Blog", "https://bair.berkeley.edu/blog/feed.xml"),
        ("Interconnects", "https://www.interconnects.ai/feed"),
        ("Eugene Yan", "https://eugeneyan.com/rss/"),
        ("Tim Dettmers", "https://timdettmers.com/feed/"),
        ("Chip Huyen", "https://huyenchip.com/feed.xml"),
        ("Horace He", "https://horace.io/feed.xml"),
        ("The Gradient", "https://thegradient.pub/rss/"),
    ], per_feed=2, max_total=14, max_age_days=10)

    _print(
        {
            "ok": True,
            "windowDays": args.days,
            "sinceDate": cutoff,
            "evalTakeovers": eval_moves,
            "trafficSpikes": traffic_spikes[:10],
            "recentReleases": new_releases,
            "freshHfPapers": fresh_papers,
            "freshOpinions": fresh_opinions,
            "freshPodcasts": fresh_podcasts,
            "freshEducation": fresh_education,
        },
        as_json=True,
    )
    return 0


def _entry_primary_category(tags: list[str]) -> str:
    ts = {t.lower() for t in tags}
    if "podcast" in ts:
        return "podcast"
    if "education" in ts:
        return "education"
    if "opinion" in ts:
        return "opinion"
    if "paper" in ts:
        return "paper"
    if "eval" in ts:
        return "eval"
    if "release" in ts:
        return "release"
    if "systems" in ts:
        return "systems"
    return "ml"


def _interleave_by_category(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Round-robin interleave stories across categories so morning starter batch & drip feel balanced."""
    order = ["paper", "opinion", "systems", "education", "podcast", "eval", "release", "ml"]
    buckets: dict[str, list[dict[str, Any]]] = {}
    for e in entries:
        c = _entry_primary_category(e.get("tags") or [])
        buckets.setdefault(c, []).append(e)
    out: list[dict[str, Any]] = []
    keys = [k for k in order if k in buckets] + [k for k in buckets if k not in order]
    while any(buckets[k] for k in keys):
        for k in keys:
            if buckets[k]:
                out.append(buckets[k].pop(0))
    return out


def cmd_research_brief(args: argparse.Namespace) -> int:
    """Signal-first daily pre-brief (modeled on Trader News's article-research-brief.mjs):
    returns live exclusions, 24h category coverage vs target quotas, eval takeovers,
    OpenRouter traffic movers, recent releases, fresh HF papers, podcasts, and education."""
    if not args.skip_sync:
        with ml_service.connect(ml_service.DB_PATH) as conn:
            ml_service.sync_epoch_benchmarks(conn, force_download=False)
            ml_service.sync_openrouter_models(conn)
            ml_service.sync_openrouter_traffic(conn)

    live_articles = _fetch_live_articles()
    known_urls, known_titles, known_arxivs = _existing_index()
    now_t = time.time()
    counts_24h: dict[str, int] = {"paper": 0, "opinion": 0, "systems": 0, "education": 0, "podcast": 0, "eval": 0, "release": 0}
    for a in live_articles:
        if now_t - float(a.get("time") or 0) <= 86400:
            cat = _entry_primary_category(a.get("tags") or ([a.get("category")] if a.get("category") else []))
            if cat in counts_24h:
                counts_24h[cat] += 1

    # Gather movers from detect-movers logic without printing prematurely
    cutoff = (datetime.date.today() - datetime.timedelta(days=args.days)).isoformat()
    with ml_service.connect(ml_service.DB_PATH) as conn:
        eval_moves = [
            dict(r) for r in conn.execute(
                """
                SELECT event_date, event_type, eval_slug, eval_name, model_name, provider, score, delta, summary
                FROM eval_events
                WHERE event_date >= ?
                ORDER BY event_date DESC, abs(delta) DESC
                LIMIT 20
                """,
                (cutoff,),
            ).fetchall()
        ]
        tr_row = conn.execute("SELECT payload_json FROM openrouter_traffic WHERE key = 'latest'").fetchone()
        new_releases = [
            dict(r) for r in conn.execute(
                """
                SELECT id, name, provider, created_date, is_open, input_price_1m, output_price_1m
                FROM openrouter_models
                WHERE created_date >= ?
                ORDER BY created_ts DESC
                LIMIT 15
                """,
                (cutoff,),
            ).fetchall()
        ]

    traffic_spikes = []
    if tr_row:
        tp = json.loads(tr_row["payload_json"])
        for m in tp.get("topModels") or []:
            chg = m.get("changePct")
            if chg is None or (isinstance(chg, (int, float)) and chg >= 10):
                traffic_spikes.append({
                    "name": m.get("name"),
                    "provider": m.get("provider"),
                    "tokens": m.get("totalTokensDisplay"),
                    "wowChangePct": chg,
                })

    import xml.etree.ElementTree as _ET

    def _poll_rss(feeds: list[tuple[str, str]], per_feed: int = 3, max_total: int = 8, max_age_days: int = 10) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for source_name, feed_url in feeds:
            try:
                req = urllib.request.Request(feed_url, headers={"User-Agent": "mlnews-agent/1.0"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    root = _ET.fromstring(resp.read())
                taken = 0
                nodes = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
                for it in nodes:
                    t = _clean_headline(it.findtext("title") or it.findtext("{http://www.w3.org/2005/Atom}title") or "")
                    l_raw = (it.findtext("link") or "").strip()
                    if not l_raw:
                        lk = it.find("{http://www.w3.org/2005/Atom}link")
                        if lk is not None:
                            l_raw = (lk.attrib.get("href") or "").strip()
                    l = _canonicalize_url(l_raw)
                    raw_pub = (
                        it.findtext("pubDate")
                        or it.findtext("{http://www.w3.org/2005/Atom}published")
                        or it.findtext("{http://www.w3.org/2005/Atom}updated")
                        or ""
                    ).strip()
                    parsed_pub = _parse_date_to_age(raw_pub)
                    if parsed_pub and parsed_pub[1] > max_age_days:
                        continue
                    if not t or not l.startswith("http") or l.rstrip("/").lower() in known_urls or t.lower() in known_titles:
                        continue
                    out.append({
                        "source": source_name,
                        "title": t,
                        "url": l,
                        "pubDate": raw_pub,
                        "publishedDate": parsed_pub[0] if parsed_pub else "",
                        "ageDays": parsed_pub[1] if parsed_pub else None,
                    })
                    taken += 1
                    if taken >= per_feed or len(out) >= max_total:
                        break
            except Exception:
                continue
        out.sort(key=lambda x: (x.get("ageDays") is None, x.get("ageDays") if x.get("ageDays") is not None else 999))
        return out

    fresh_papers = []
    if not args.skip_hf:
        try:
            req = urllib.request.Request("https://huggingface.co/api/daily_papers?limit=20", headers={"User-Agent": "mlnews-agent/1.0"})
            with urllib.request.urlopen(req, timeout=12) as resp:
                items = json.loads(resp.read().decode("utf-8"))
            for entry in items:
                paper = entry.get("paper") or {}
                pid = (paper.get("id") or "").strip()
                title = _clean_headline(paper.get("title") or entry.get("title") or "")
                url = f"https://arxiv.org/abs/{pid}" if pid else ""
                if not pid or not title or pid in known_arxivs or url.lower() in known_urls:
                    continue
                fresh_papers.append({
                    "arxivId": pid,
                    "title": title,
                    "url": url,
                    "upvotes": paper.get("upvotes") or 0,
                    "summary": (paper.get("summary") or "")[:240],
                })
                if len(fresh_papers) >= 10:
                    break
        except Exception as e:
            fresh_papers = [{"error": str(e)}]

    fresh_podcasts = [] if args.skip_hf else _poll_rss([
        ("Dwarkesh Podcast", "https://api.substack.com/feed/podcast/69345.rss"),
        ("Latent Space", "https://podcast.latent.space/eng.xml"),
        ("Machine Learning Street Talk", "https://anchor.fm/s/1e4a0eac/podcast/rss"),
    ], max_age_days=14)
    fresh_education = [] if args.skip_hf else _poll_rss([
        ("Ahead of AI", "https://magazine.sebastianraschka.com/feed"),
        ("Lil'Log", "https://lilianweng.github.io/index.xml"),
    ], max_age_days=21)
    fresh_opinions = [] if args.skip_hf else _poll_rss([
        ("arg min", "https://www.argmin.net/feed"),
        ("Francis Bach", "https://francisbach.com/feed/"),
        ("Rodney Brooks", "https://rodneybrooks.com/feed/"),
        ("AI Snake Oil", "https://www.aisnakeoil.com/feed"),
        ("BAIR Blog", "https://bair.berkeley.edu/blog/feed.xml"),
        ("Interconnects", "https://www.interconnects.ai/feed"),
        ("Eugene Yan", "https://eugeneyan.com/rss/"),
        ("Tim Dettmers", "https://timdettmers.com/feed/"),
        ("Chip Huyen", "https://huyenchip.com/feed.xml"),
        ("Horace He", "https://horace.io/feed.xml"),
        ("The Gradient", "https://thegradient.pub/rss/"),
    ], per_feed=2, max_total=14, max_age_days=10)

    network_signals: dict[str, Any] = {"ok": False, "note": "signal store not available locally"}
    for candidate in (Path("/home/deploy/apps/allthenews/scripts"), Path("/Users/mac/code/allthenews/scripts")):
        if (candidate / "signals_store.py").exists():
            try:
                if str(candidate) not in sys.path:
                    sys.path.insert(0, str(candidate))
                import signals_store as _sig
                with _sig.connect() as sconn:
                    network_signals = _sig.query_signals(
                        sconn, site="ml-news", days=4, hn_newest_limit=25, hn_gems_limit=12, hn_frontpage_limit=3, reddit_limit=20, min_hn_score=1, min_reddit_score=0, exclude_urls=known_urls
                    )
                break
            except Exception as e:
                network_signals = {"ok": False, "error": str(e)}

    _print({
        "ok": True,
        "date": datetime.date.today().isoformat(),
        "freshnessPolicy": "Quality #1. Target <=72h for news/evals/releases, <=7d for opinions/podcasts (hard gate 14d; 21d for papers/systems/education). Rare timeless niche technical gems allowed via timeless=true (max 2/batch).",
        "dailyTargets": {
            "paper": "3-4 (broad ML: robotics, vision, RL, science, LLMs; every paper gets a SmallDocs explainer)",
            "opinion": "2-3 (broad ML essays — robotics, RL, theory, hardware, evals, science, not just LLMs)",
            "systems": "2-3",
            "education": "2-3 (articles + videos)",
            "podcast": "1-2",
            "eval": "1-2",
            "release": "1-2",
        },
        "publishedLast24h": counts_24h,
        "exclusions": {
            "coveredUrlCount": len(known_urls),
            "coveredArxivIds": sorted(known_arxivs)[-40:],
            "recentTitles": [a.get("title") for a in live_articles[:30] if a.get("title")],
        },
        "evalTakeovers": eval_moves,
        "trafficSpikes": traffic_spikes[:10],
        "recentReleases": new_releases,
        "freshHfPapers": fresh_papers,
        "freshOpinions": fresh_opinions,
        "freshPodcasts": fresh_podcasts,
        "freshEducation": fresh_education,
        "networkSignals": network_signals,
    })
    return 0


def cmd_ingest_story(args: argparse.Namespace) -> int:
    articles: list[dict[str, Any]] = []
    if args.file:
        raw_txt = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8")
        raw = json.loads(raw_txt)
        articles = raw.get("articles") if isinstance(raw, dict) else raw
        if not isinstance(articles, list):
            _print({"ok": False, "error": "JSON file must contain a list or {'articles': [...]}"})
            return 1
    else:
        if not args.title or not args.url:
            _print({"ok": False, "error": "Provide --title and --url (or --file batch.json)"})
            return 1
        tags = [t.strip().lower() for t in (args.tags or "").split(",") if t.strip()]
        item: dict[str, Any] = {
            "title": args.title.strip(),
            "url": args.url.strip(),
            "source": (args.source or "").strip(),
            "tags": tags or ["paper"],
        }
        if args.explainer_url:
            item["explainer_url"] = args.explainer_url.strip()
        articles.append(item)

    known_urls, known_titles, known_arxivs = _existing_index()
    skip_verify = bool(getattr(args, "no_verify", False))

    # Pre-filter basic shape before parallel live verification
    candidates: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for a in articles:
        title = _clean_headline(str(a.get("title") or ""))
        url = str(a.get("url") or "").strip()
        explainer = str(a.get("explainer_url") or "").strip()
        if not title or not _valid_http_url(url):
            skipped.append({"reason": "invalid-title-or-url", "title": title, "url": url})
            continue
        if explainer and not _valid_http_url(explainer):
            skipped.append({"reason": "invalid-explainer-url", "title": title, "explainer_url": explainer})
            continue
        tags_clean = list(dict.fromkeys(str(t).strip().lower() for t in (a.get("tags") or []) if str(t).strip()))
        candidates.append({
            "title": title,
            "url": url,
            "source": str(a.get("source") or "").strip(),
            "tags": tags_clean,
            "timeless": bool(a.get("timeless") or "timeless" in tags_clean or "evergreen" in tags_clean),
            "explainer_url": explainer,
        })

    # Live-verify every URL in parallel (HTTP status, redirects, paywall/homepage block, title overlap, freshness)
    def _check_one(item: dict[str, Any]) -> tuple[dict[str, Any], bool, str, str, bool]:
        cat = _entry_primary_category(item["tags"])
        item_max_age = 21 if cat in ("paper", "systems", "education") else args.max_age_days
        allow_tl = bool(item.get("timeless")) and cat in ("paper", "systems", "education")
        ok, final_url, reason, used_tl = _verify_article_url(
            item["url"],
            item["title"],
            skip_verify=skip_verify,
            max_age_days=item_max_age,
            allow_timeless=allow_tl,
        )
        if ok and item["explainer_url"] and not skip_verify:
            e_ok, _, e_reason, _ = _verify_article_url(item["explainer_url"], "SmallDocs", skip_verify=True)
            if not e_ok:
                return item, False, final_url, f"explainer-{e_reason}", False
        return item, ok, final_url, reason, used_tl

    with ThreadPoolExecutor(max_workers=min(8, max(1, len(candidates)))) as pool:
        results = list(pool.map(_check_one, candidates))

    validated: list[dict[str, Any]] = []
    batch_urls: set[str] = set()
    batch_titles: set[str] = set()
    batch_arxivs: set[str] = set()
    timeless_used = 0

    for item, ok, final_url, reason, used_tl in results:
        if not ok:
            skipped.append({"reason": reason, "title": item["title"], "url": item["url"]})
            continue
        if used_tl:
            if timeless_used >= 2:
                skipped.append({"reason": "timeless-cap-exceeded(max=2)", "title": item["title"], "url": final_url})
                continue
            timeless_used += 1
        url_key = final_url.rstrip("/").lower()
        title_key = " ".join(item["title"].lower().split())
        arxiv_id = _extract_arxiv_id(final_url)
        has_explainer = bool(item["explainer_url"])

        # 3-layer dedup: URL, normalized title, and arXiv ID (allow updating existing URL when attaching an explainer)
        if not args.allow_duplicate and not has_explainer:
            if url_key in known_urls or url_key in batch_urls:
                skipped.append({"reason": "duplicate-url", "title": item["title"], "url": final_url})
                continue
            if title_key in known_titles or title_key in batch_titles:
                skipped.append({"reason": "duplicate-title", "title": item["title"], "url": final_url})
                continue
            if arxiv_id and (arxiv_id in known_arxivs or arxiv_id in batch_arxivs):
                skipped.append({"reason": f"duplicate-arxiv({arxiv_id})", "title": item["title"], "url": final_url})
                continue

        batch_urls.add(url_key)
        batch_titles.add(title_key)
        if arxiv_id:
            batch_arxivs.add(arxiv_id)

        clean: dict[str, Any] = {
            "title": item["title"],
            "url": final_url,
            "source": item["source"],
            "tags": item["tags"] or ["paper"],
        }
        if has_explainer:
            clean["explainer_url"] = item["explainer_url"]
        validated.append(clean)

    # Round-robin interleave categories so starter batch & drip feed stay varied
    validated = _interleave_by_category(validated)
    default_pub_now = min(5, len(validated))
    payload = {
        "publishNow": args.publish_now if args.publish_now is not None else default_pub_now,
        "articles": validated,
    }
    if args.dry_run:
        _print({"ok": True, "dryRun": True, "queued": len(validated), "publishNow": payload["publishNow"], "skipped": skipped, "payload": payload})
        return 0

    if not validated:
        _print({"ok": False, "error": "No valid verified articles to queue", "skipped": skipped})
        return 1

    INBOX_DIR.mkdir(parents=True, exist_ok=True)
    tmp_path = INBOX_DIR / f".agent-{int(time.time() * 1000)}.tmp"
    final_path = INBOX_DIR / f"agent-{int(time.time() * 1000)}.json"
    tmp_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp_path.replace(final_path)

    _print({"ok": True, "queued": len(validated), "publishNow": payload["publishNow"], "skipped": skipped, "inboxFile": str(final_path)})
    return 0


def cmd_ingest_traffic(args: argparse.Namespace) -> int:
    raw = json.loads(Path(args.file).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        _print({"ok": False, "error": "Traffic snapshot JSON must be an object"})
        return 1

    valid_keys = {"asOfDate", "summary", "charts", "topModels", "byLab", "topApps", "categories"}
    present_keys = valid_keys & set(raw.keys())
    if not present_keys:
        _print({"ok": False, "error": f"Snapshot must contain at least one of {sorted(valid_keys)}"})
        return 1

    if args.dry_run:
        _print({"ok": True, "dryRun": True, "keysToMerge": sorted(present_keys)})
        return 0

    ts = ml_service.now_ts()
    with ml_service.connect(ml_service.DB_PATH) as conn:
        existing_row = conn.execute("SELECT payload_json FROM openrouter_traffic WHERE key = 'latest'").fetchone()
        merged = json.loads(existing_row["payload_json"]) if (existing_row and not args.replace) else {}
        for k in present_keys:
            merged[k] = raw[k]
        if "asOfDate" not in merged:
            merged["asOfDate"] = datetime.date.today().isoformat()
        conn.execute(
            "INSERT OR REPLACE INTO openrouter_traffic(key, payload_json, updated_at) VALUES ('latest', ?, ?)",
            (json.dumps(merged, ensure_ascii=False), ts),
        )
        conn.execute(
            "INSERT OR REPLACE INTO sync_meta(key, value, updated_at) VALUES ('traffic_synced_at', ?, ?)",
            (datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC (agent)"), ts),
        )
        conn.commit()

    _print({"ok": True, "mergedKeys": sorted(present_keys), "asOfDate": merged.get("asOfDate")})
    return 0


def cmd_ingest_eval_score(args: argparse.Namespace) -> int:
    spec = CATALOG_BY_SLUG.get(args.eval)
    if not spec:
        _print({"ok": False, "error": f"Unknown eval slug '{args.eval}'. Valid: {sorted(CATALOG_BY_SLUG)}"})
        return 1

    provider = ml_service.normalize_provider(args.provider, args.model)
    model_slug = ml_service.slugify(args.model)
    mk = ml_service.canonical_match_key(args.model)
    rdate = (args.date or datetime.date.today().isoformat())[:10]
    meta: dict[str, Any] = {}
    if args.cost:
        meta["evalCost"] = args.cost.strip()
    if args.detail:
        meta["detail"] = args.detail.strip()
    if args.harness:
        meta["harness"] = args.harness.strip()
    if args.reasoning:
        meta["reasoning"] = args.reasoning.strip()
    if args.se:
        meta["se"] = args.se.strip()
    if args.log_url and _valid_http_url(args.log_url):
        meta["logUrl"] = args.log_url.strip()
    meta["runDate"] = rdate

    record = {
        "eval_slug": args.eval,
        "model_slug": model_slug,
        "model_name": args.model.strip(),
        "raw_model": args.model.strip(),
        "provider": provider,
        "is_open": 1 if args.open else 0,
        "score": float(args.score),
        "effort": args.reasoning or "",
        "release_date": rdate,
        "match_key": mk,
        "meta_json": json.dumps(meta, ensure_ascii=False),
    }

    if args.dry_run:
        _print({"ok": True, "dryRun": True, "record": record})
        return 0

    ts = ml_service.now_ts()
    with ml_service.connect(ml_service.DB_PATH) as conn:
        conn.execute(
            """INSERT OR REPLACE INTO eval_entries
               (eval_slug, model_slug, model_name, raw_model, provider, is_open, score, effort, release_date, match_key, meta_json, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                record["eval_slug"], record["model_slug"], record["model_name"], record["raw_model"],
                record["provider"], record["is_open"], record["score"], record["effort"],
                record["release_date"], record["match_key"], record["meta_json"], ts,
            ),
        )
        rows = [
            dict(r)
            for r in conn.execute("SELECT * FROM eval_entries WHERE eval_slug = ? ORDER BY score DESC", (args.eval,)).fetchall()
        ]
        ml_service._record_frontier_events(conn, spec, rows)
        rank = next((i for i, r in enumerate(rows, 1) if r["model_slug"] == model_slug), len(rows))
        conn.commit()

    _print({"ok": True, "eval": args.eval, "model": record["model_name"], "rank": rank, "totalModels": len(rows)})
    return 0


def cmd_ingest_logo(args: argparse.Namespace) -> int:
    slug = ml_service.slugify(args.slug)
    dest = LOGOS_DIR / f"{slug}.svg"
    if args.url:
        if not _valid_http_url(args.url):
            _print({"ok": False, "error": "Invalid SVG URL"})
            return 1
        req = urllib.request.Request(args.url, headers={"User-Agent": "mlnews-agent/1.0"})
        raw = urllib.request.urlopen(req, timeout=12).read()
    elif args.svg_path:
        raw = Path(args.svg_path).read_bytes()
    else:
        _print({"ok": False, "error": "Provide --url or --svg-path"})
        return 1

    if b"<svg" not in raw[:512].lower():
        _print({"ok": False, "error": "Input does not appear to be an SVG file"})
        return 1

    if args.dry_run:
        _print({"ok": True, "dryRun": True, "dest": str(dest), "bytes": len(raw)})
        return 0

    LOGOS_DIR.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(raw)
    _print({"ok": True, "dest": str(dest), "bytes": len(raw)})
    return 0


def cmd_ping_indexnow(args: argparse.Namespace) -> int:
    import seo_pages
    site = (args.site or seo_pages.SITE_URL).rstrip("/")
    host = urllib.parse.urlparse(site).netloc or "mlnews.fyi"
    urls = [f"{site}{p}" for p in (args.paths or ["/", "/evals", "/open-weights", "/traffic", "/pricing", "/releases", "/labs", "/models", "/llms.txt"])]
    payload = {
        "host": host,
        "key": seo_pages.INDEXNOW_KEY,
        "keyLocation": f"{site}{seo_pages.INDEXNOW_PATH}",
        "urlList": urls,
    }
    if args.dry_run:
        _print({"ok": True, "dryRun": True, "payload": payload})
        return 0
    req = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            _print({"ok": True, "status": resp.status, "submitted": len(urls)})
            return 0
    except Exception as e:
        _print({"ok": False, "error": str(e), "submitted": len(urls)})
        return 1


def main() -> int:
    ap = argparse.ArgumentParser(description="ML News daily research & agent ingest CLI.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="Show SQLite telemetry health, freshness, and counts").set_defaults(fn=cmd_status)

    p_sync = sub.add_parser("sync", help="Run live Epoch AI + OpenRouter models & traffic sync")
    p_sync.add_argument("--force", action="store_true", help="Force re-download of Epoch AI archive")
    p_sync.set_defaults(fn=cmd_sync)

    p_mov = sub.add_parser("detect-movers", help="List recent eval takeovers, traffic spikes, releases & fresh HF papers")
    p_mov.add_argument("--days", type=int, default=14, help="Lookback window in days (default: 14)")
    p_mov.add_argument("--skip-hf", action="store_true", help="Skip Hugging Face Daily Papers fetch")
    p_mov.set_defaults(fn=cmd_detect_movers)

    p_rb = sub.add_parser("research-brief", help="Signal-first daily pre-brief: exclusions, 24h quotas, eval/traffic movers & fresh RSS")
    p_rb.add_argument("--days", type=int, default=7, help="Lookback window in days (default: 7)")
    p_rb.add_argument("--skip-sync", action="store_true", help="Skip Epoch/OpenRouter sync before building brief")
    p_rb.add_argument("--skip-hf", action="store_true", help="Skip external HF/RSS fetches")
    p_rb.set_defaults(fn=cmd_research_brief)

    p_st = sub.add_parser("ingest-story", help="Live-verify and queue stories (+ optional SmallDocs explainer_url) into Sharc inbox")
    p_st.add_argument("--title", help="Story headline")
    p_st.add_argument("--url", help="Canonical story URL")
    p_st.add_argument("--source", default="", help="Source label (e.g. Epoch AI, OpenRouter, arXiv)")
    p_st.add_argument("--tags", default="", help="Comma-separated tags (e.g. paper,reasoning or eval,coding)")
    p_st.add_argument("--explainer-url", default="", help="Published SmallDocs Cloud URL for plain-English explainer")
    p_st.add_argument("--file", help="Path to JSON batch file")
    p_st.add_argument("--publish-now", type=int, default=None, help="Starter batch to publish immediately (default: min(5, queued)); rest drip across the day")
    p_st.add_argument("--allow-duplicate", action="store_true", help="Allow queuing an existing URL")
    p_st.add_argument("--no-verify", action="store_true", help="Skip live HTTP/title URL verification (testing only)")
    p_st.add_argument("--max-age-days", type=int, default=14, help="Max article age in days for non-timeless stories (default: 14)")
    p_st.add_argument("--dry-run", action="store_true", help="Validate & live-verify URLs without writing to inbox")
    p_st.set_defaults(fn=cmd_ingest_story)

    p_tr = sub.add_parser("ingest-traffic", help="Merge or replace OpenRouter traffic snapshot in SQLite from JSON")
    p_tr.add_argument("--file", required=True, help="Path to traffic snapshot JSON")
    p_tr.add_argument("--replace", action="store_true", help="Replace entire snapshot instead of merging keys")
    p_tr.add_argument("--dry-run", action="store_true")
    p_tr.set_defaults(fn=cmd_ingest_traffic)

    p_ev = sub.add_parser("ingest-eval-score", help="Insert/update a verified benchmark score and recompute takeovers")
    p_ev.add_argument("--eval", required=True, help="Eval slug (e.g. cursorbench, gpqa-diamond)")
    p_ev.add_argument("--model", required=True, help="Model display name")
    p_ev.add_argument("--provider", required=True, help="Lab/provider name")
    p_ev.add_argument("--score", type=float, required=True, help="Numeric score in eval units")
    p_ev.add_argument("--date", default="", help="Release/run date YYYY-MM-DD")
    p_ev.add_argument("--open", action="store_true", help="Mark as open-weight model")
    p_ev.add_argument("--cost", default="", help="Eval run cost (e.g. $8.40/task)")
    p_ev.add_argument("--detail", default="", help="Eval-specific detail (e.g. 92K tok · 64 steps)")
    p_ev.add_argument("--harness", default="", help="Agent/harness name")
    p_ev.add_argument("--reasoning", default="", help="Reasoning effort level")
    p_ev.add_argument("--se", default="", help="Standard error (e.g. ±1.2%%)")
    p_ev.add_argument("--log-url", default="", help="Transcript/log viewer URL")
    p_ev.add_argument("--dry-run", action="store_true")
    p_ev.set_defaults(fn=cmd_ingest_eval_score)

    p_lg = sub.add_parser("ingest-logo", help="Save a lab SVG logo into static/logos/<slug>.svg")
    p_lg.add_argument("--slug", required=True, help="Logo filename slug (e.g. xiaomi)")
    p_lg.add_argument("--url", default="", help="SVG download URL")
    p_lg.add_argument("--svg-path", default="", help="Local SVG file path")
    p_lg.add_argument("--dry-run", action="store_true")
    p_lg.set_defaults(fn=cmd_ingest_logo)

    p_in = sub.add_parser("ping-indexnow", help="Submit key ML News hub URLs to IndexNow (Bing/Yandex/AI crawlers)")
    p_in.add_argument("--site", default="", help="Site origin (default https://mlnews.fyi)")
    p_in.add_argument("--paths", nargs="*", default=[], help="Optional paths to submit")
    p_in.add_argument("--dry-run", action="store_true")
    p_in.set_defaults(fn=cmd_ping_indexnow)

    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
