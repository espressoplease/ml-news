#!/usr/bin/env python3
"""Server-rendered programmatic SEO pages, AEO (/llms.txt, /llms-full.txt),
sitemaps, robots.txt, RSS 2.0 feeds, and IndexNow for ML News (https://mlnews.fyi).

Dependency-free Python stdlib. Reads live data directly from ml.sqlite3 via
ml_service query functions and fetches curated stories from the local Arc server
(127.0.0.1:8082/articles.json) with a short in-memory cache.
"""

from __future__ import annotations

import datetime
import email.utils
import html
import json
import logging
import os
import re
import sqlite3
import threading
import time
import urllib.request
from typing import Any, Callable, Optional
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

log = logging.getLogger("ml-seo")

SITE_URL = os.environ.get("SITE_URL", "https://mlnews.fyi").rstrip("/")
SITE_NAME = "ML News"
SITE_EMAIL = "hi@mlnews.fyi"
REF_SOURCE = "mlnews.fyi"
SISTER_HOSTS = {
    "venturenews.fyi", "www.venturenews.fyi",
    "tradernews.fyi", "www.tradernews.fyi",
    "mlnews.fyi", "www.mlnews.fyi",
}
SIGNED_PARAMS = {"x-amz-signature", "signature", "googleaccessid", "sig", "token"}


def with_ref(url: str) -> str:
    """Append ?utm_source=<site> to outbound external HTTP(S) URLs safely."""
    if not url or not isinstance(url, str):
        return url or ""
    raw = url.strip()
    if not raw.startswith(("http://", "https://")):
        return raw
    try:
        parts = urlsplit(raw)
        host = (parts.hostname or "").lower()
        if not host or host in SISTER_HOSTS:
            return raw
        if host in ("x.com", "twitter.com") and parts.path.startswith("/intent/"):
            return raw
        qsl = parse_qsl(parts.query, keep_blank_values=True)
        low_keys = {k.lower() for k, _ in qsl}
        if "utm_source" in low_keys or (low_keys & SIGNED_PARAMS):
            return raw
        qsl.append(("utm_source", REF_SOURCE))
        path = parts.path or "/"
        return urlunsplit((parts.scheme, parts.netloc, path, urlencode(qsl, doseq=True), parts.fragment))
    except Exception:
        return raw
ARC_PORT = int(os.environ.get("ML_ARC_PORT", os.environ.get("PORT", "8082")))
INDEXNOW_KEY = "ml82f4c9a17e3b6d0f5a2c8e1b4d9a7f2e"
INDEXNOW_PATH = f"/indexnow-{INDEXNOW_KEY}.txt"

ML_LOGO_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 64 64" '
    'role="img" aria-label="ML News" style="display:block;border-radius:6px;flex-shrink:0">'
    '<rect width="64" height="64" rx="14" fill="#182230"/>'
    '<g stroke="#34d399" stroke-width="2.6" stroke-linecap="round" opacity="0.6">'
    '<line x1="16" y1="20" x2="32" y2="15"/><line x1="16" y1="20" x2="32" y2="32"/>'
    '<line x1="16" y1="44" x2="32" y2="32"/><line x1="16" y1="44" x2="32" y2="49"/>'
    '<line x1="32" y1="15" x2="48" y2="24"/><line x1="32" y1="32" x2="48" y2="24"/>'
    '<line x1="32" y1="32" x2="48" y2="42"/><line x1="32" y1="49" x2="48" y2="42"/>'
    '</g>'
    '<circle cx="16" cy="20" r="4.8" fill="#6ee7b7"/><circle cx="16" cy="44" r="4.8" fill="#6ee7b7"/>'
    '<circle cx="32" cy="15" r="5" fill="#ffffff"/><circle cx="32" cy="32" r="5.4" fill="#34d399"/>'
    '<circle cx="32" cy="49" r="5" fill="#ffffff"/>'
    '<circle cx="48" cy="24" r="5.2" fill="#93c5fd"/><circle cx="48" cy="42" r="5.2" fill="#93c5fd"/>'
    '</svg>'
)

_ARTICLES_LOCK = threading.Lock()
_ARTICLES_CACHE: dict[str, Any] = {"ts": 0.0, "items": []}


def esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s or "item"


def fmt_date(d: str) -> str:
    if not d:
        return ""
    try:
        dt = datetime.date.fromisoformat(str(d)[:10])
        return dt.strftime("%b %d, %Y").replace(" 0", " ")
    except Exception:
        return str(d)


def fmt_price(p: Any) -> str:
    if p is None:
        return "—"
    try:
        v = float(p)
    except Exception:
        return "—"
    if v <= 0:
        return "Free"
    if v < 0.1:
        return f"${v:.3f}"
    if v < 10:
        return f"${v:.2f}"
    return f"${v:.1f}"


def fetch_arc_articles(force: bool = False) -> list[dict[str, Any]]:
    now_t = time.time()
    with _ARTICLES_LOCK:
        if not force and (now_t - _ARTICLES_CACHE["ts"]) < 60 and _ARTICLES_CACHE["items"]:
            return _ARTICLES_CACHE["items"]
    url = f"http://127.0.0.1:{ARC_PORT}/articles.json?limit=250"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "MLNews-SEO/1.0"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            items = data.get("articles") or []
            if isinstance(items, list):
                with _ARTICLES_LOCK:
                    _ARTICLES_CACHE["ts"] = now_t
                    _ARTICLES_CACHE["items"] = items
                return items
    except Exception as e:
        log.debug("fetch_arc_articles failed: %s", e)
    with _ARTICLES_LOCK:
        return list(_ARTICLES_CACHE["items"])


def _jsonld_script(obj: dict[str, Any]) -> str:
    raw = json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")
    return f'<script type="application/ld+json">{raw}</script>'


def _faq_jsonld(qa: list[tuple[str, str]]) -> str:
    return _jsonld_script({
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": q,
                "acceptedAnswer": {"@type": "Answer", "text": a},
            }
            for q, a in qa
        ],
    })


SEO_CSS = """
:root{--bg:#f6f6ef;--card:#ffffff;--ink:#1a1a18;--muted:#68645a;--line:#e3dfd3;--accent:#235c3b;--accent-bg:#edf7f1;--indigo:#2b3a9f;--indigo-bg:#eef2ff}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 -apple-system,BlinkMacSystemFont,"Inter","Segoe UI",sans-serif}
a{color:var(--indigo);text-decoration:none}
a:hover{text-decoration:underline}
.seo-wrap{max-width:1040px;margin:0 auto;padding:0 18px 48px}
.seo-nav{background:#ffffff;border-bottom:1px solid var(--line);position:sticky;top:0;z-index:20}
.seo-nav-in{max-width:1040px;margin:0 auto;padding:10px 18px;display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}
.seo-brand{display:inline-flex;align-items:center;gap:9px;color:var(--ink);font-weight:800;font-size:15.5px;letter-spacing:-0.02em}
.seo-brand:hover{text-decoration:none}
.seo-links{display:flex;align-items:center;gap:14px;flex-wrap:wrap;font-size:13.5px;font-weight:600}
.seo-links a{color:#4d4a43}
.seo-links a:hover,.seo-links a.is-cur{color:var(--ink)}
.seo-crumbs{font-size:13px;color:var(--muted);margin:18px 0 8px}
.seo-hero{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:22px 24px;margin:12px 0 18px}
.seo-hero h1{margin:0 0 8px;font-size:28px;line-height:1.2;letter-spacing:-0.025em}
.seo-lead{margin:0 0 14px;color:#3d3a34;font-size:15.5px;max-width:780px}
.seo-cta-row{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
.seo-btn{display:inline-flex;align-items:center;gap:6px;background:var(--ink);color:#fff;padding:8px 14px;border-radius:9px;font-size:13.5px;font-weight:700}
.seo-btn:hover{text-decoration:none;background:#30302b}
.seo-btn.is-soft{background:var(--indigo-bg);color:var(--indigo);border:1px solid #cbd5fb}
.seo-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px;margin:16px 0}
.seo-kpi{background:var(--card);border:1px solid var(--line);border-radius:11px;padding:12px 14px}
.seo-kpi-v{font:800 21px/1.15 ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--ink)}
.seo-kpi-k{font-size:12.5px;color:var(--muted);margin-top:4px}
.seo-card{background:var(--card);border:1px solid var(--line);border-radius:13px;padding:18px 20px;margin:16px 0}
.seo-card h2{margin:0 0 12px;font-size:18px;letter-spacing:-0.015em}
.seo-table{width:100%;border-collapse:collapse;font-size:14px}
.seo-table th{text-align:left;font-size:12px;text-transform:uppercase;letter-spacing:0.04em;color:var(--muted);padding:8px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
.seo-table td{padding:10px 8px;border-bottom:1px solid #efece4;vertical-align:top}
.seo-table th.num,.seo-table td.num{text-align:right;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;white-space:nowrap}
.seo-pill{display:inline-block;padding:2px 8px;border-radius:99px;font-size:12px;font-weight:700;background:#f2efe8;color:#4a4740}
.seo-pill.is-open{background:var(--accent-bg);color:var(--accent)}
.seo-pill.is-indigo{background:var(--indigo-bg);color:var(--indigo)}
.seo-qa{display:grid;gap:12px}
.seo-qa dt{font-weight:700;color:var(--ink);margin:0 0 3px}
.seo-qa dd{margin:0;color:#413e38;font-size:14.5px}
.seo-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px}
.seo-tile{display:block;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;color:var(--ink)}
.seo-tile:hover{text-decoration:none;border-color:#b9b2a2}
.seo-foot{margin-top:34px;padding-top:16px;border-top:1px solid var(--line);font-size:13px;color:var(--muted);display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px}
@media (max-width:680px){.seo-hero h1{font-size:23px}.seo-table{font-size:13px}}
"""


def render_shell(
    title: str,
    description: str,
    canonical_path: str,
    body_html: str,
    active_nav: str = "",
    jsonld_blocks: Optional[list[str]] = None,
) -> str:
    canon = f"{SITE_URL}{canonical_path}"
    nav_items = [
        ("/", "Live Feed", ""),
        ("/evals", "Evals", "evals"),
        ("/open-weights", "Open Weights", "open"),
        ("/traffic", "Traffic", "traffic"),
        ("/pricing", "Pricing", "pricing"),
        ("/releases", "Releases", "releases"),
        ("/labs", "Labs", "labs"),
        ("/models", "Models", "models"),
        ("/rss", "RSS", "rss"),
    ]
    nav_links = "".join(
        f'<a href="{href}"{" class=\"is-cur\"" if key == active_nav else ""}>{esc(label)}</a>'
        for href, label, key in nav_items
    )
    ld = "\n".join(jsonld_blocks or [])
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{esc(canon)}">
<link rel="alternate" type="application/rss+xml" title="ML News RSS" href="{esc(SITE_URL)}/rss">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:type" content="website">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(canon)}">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(description)}">
<link rel="icon" type="image/svg+xml" href="/ml-logo.svg?v=2">
<style>{SEO_CSS}</style>
{ld}
</head>
<body>
<header class="seo-nav">
  <div class="seo-nav-in">
    <a class="seo-brand" href="/">{ML_LOGO_SVG}<span>ML News</span></a>
    <nav class="seo-links" aria-label="ML News directory">{nav_links}</nav>
  </div>
</header>
<main class="seo-wrap">
{body_html}
<footer class="seo-foot">
  <span>ML News (mlnews.fyi) · Live LLM evals, OpenRouter traffic, API pricing &amp; visual paper explainers</span>
  <span><a href="/llms.txt">llms.txt</a> · <a href="/llms-full.txt">llms-full.txt</a> · <a href="/sitemap.xml">sitemap.xml</a> · <a href="/rss">RSS</a></span>
</footer>
</main>
<script src="/pulse.js" defer></script>
</body>
</html>"""


def render_robots_txt() -> tuple[int, str, str]:
    body = "\n".join([
        "User-agent: *",
        "Allow: /",
        "Disallow: /p",
        "Disallow: /vote",
        "Disallow: /vote-url",
        "Disallow: /hide",
        "Disallow: /login",
        "Disallow: /oauth-google",
        "Disallow: /visited.json",
        "Disallow: /ad-click",
        "",
        f"Sitemap: {SITE_URL}/sitemap.xml",
        f"# AI / LLM index: {SITE_URL}/llms.txt",
    ]) + "\n"
    return 200, "text/plain; charset=utf-8", body


def render_indexnow_key() -> tuple[int, str, str]:
    return 200, "text/plain; charset=utf-8", INDEXNOW_KEY


def render_sitemap_xml(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    today = datetime.date.today().isoformat()
    urls: list[tuple[str, str, str]] = [
        ("/", "1.0", "hourly"),
        ("/evals", "0.95", "daily"),
        ("/open-weights", "0.9", "daily"),
        ("/traffic", "0.9", "daily"),
        ("/pricing", "0.9", "daily"),
        ("/releases", "0.85", "daily"),
        ("/labs", "0.85", "daily"),
        ("/models", "0.85", "daily"),
        ("/llms.txt", "0.7", "daily"),
        ("/rss", "0.7", "hourly"),
    ]
    evals_data = ml_mod.query_all_evals(conn, range_key="1y")
    for ev in evals_data.get("evals") or []:
        urls.append((f"/eval/{ev['slug']}", "0.9", "daily"))
    for prov in evals_data.get("providers") or []:
        urls.append((f"/lab/{slugify(prov)}", "0.8", "daily"))
    seen_models: set[str] = set()
    rows = conn.execute(
        """
        SELECT model_slug, COUNT(DISTINCT eval_slug) AS cnt
        FROM eval_entries
        GROUP BY model_slug
        ORDER BY cnt DESC, MAX(release_date) DESC
        LIMIT 160
        """
    ).fetchall()
    for r in rows:
        ms = r["model_slug"]
        if ms and ms not in seen_models:
            seen_models.add(ms)
            urls.append((f"/model/{ms}", "0.75", "weekly"))

    chunks = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for path, prio, freq in urls:
        chunks.append(
            f"  <url><loc>{esc(SITE_URL + path)}</loc><lastmod>{today}</lastmod>"
            f"<changefreq>{freq}</changefreq><priority>{prio}</priority></url>"
        )
    chunks.append("</urlset>")
    return 200, "application/xml; charset=utf-8", "\n".join(chunks)


def render_llms_txt(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    evals_data = ml_mod.query_all_evals(conn, range_key="1y")
    traffic_data = ml_mod.query_traffic(conn, range_key="1y")
    evals = evals_data.get("evals") or []
    summary = traffic_data.get("summary") or {}
    lines = [
        f"# {SITE_NAME} ({SITE_URL})",
        "",
        "> Daily machine learning news, plain-English visual paper explainers, live frontier LLM eval leaderboards (Epoch AI), OpenRouter token market share, and live API token pricing.",
        "",
        "## Live Snapshot",
        f"- Active frontier benchmarks tracked: {len(evals)}",
        f"- OpenRouter weekly volume: {summary.get('totalTokensDisplay', 'N/A')} tokens · {summary.get('totalRequestsDisplay', 'N/A')} requests",
        f"- Updated: {evals_data.get('syncedAt') or datetime.date.today().isoformat()}",
        "",
        "## Key Hubs",
        f"- [Live Front Page & Interactive Explorer]({SITE_URL}/)",
        f"- [All 20 LLM Benchmarks]({SITE_URL}/evals)",
        f"- [Open-Weights Frontier Leaderboard]({SITE_URL}/open-weights)",
        f"- [OpenRouter Weekly LLM Traffic & Market Share]({SITE_URL}/traffic)",
        f"- [Live LLM API Token Pricing]({SITE_URL}/pricing)",
        f"- [Recent Frontier Model Releases]({SITE_URL}/releases)",
        f"- [AI Labs Directory]({SITE_URL}/labs)",
        f"- [Models Directory]({SITE_URL}/models)",
        f"- [Full Machine-Readable Digest]({SITE_URL}/llms-full.txt)",
        f"- [RSS 2.0 Feed]({SITE_URL}/rss)",
        "",
        "## Current #1 Leaders by Benchmark",
    ]
    for ev in evals[:20]:
        ld = ev.get("leader") or {}
        op = ev.get("openLeader") or {}
        open_part = f" | Open #1: {op.get('modelName')} ({op.get('scoreDisplay')})" if op.get("modelName") else ""
        lines.append(
            f"- [{ev['shortName']}]({SITE_URL}/eval/{ev['slug']}) ({ev['category']}): "
            f"#1 {ld.get('modelName', 'N/A')} ({ld.get('provider', '')}, {ld.get('scoreDisplay', '')}){open_part}"
        )
    return 200, "text/markdown; charset=utf-8", "\n".join(lines) + "\n"


def render_llms_full_txt(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    _, _, base = render_llms_txt(conn, ml_mod)
    traffic = ml_mod.query_traffic(conn, range_key="1y")
    pricing = ml_mod.query_pricing(conn, sort_by="smartest")
    articles = fetch_arc_articles()[:25]

    lines = [base.rstrip(), "", "## OpenRouter Weekly Traffic by Lab"]
    for lab in (traffic.get("byLab") or [])[:12]:
        lines.append(f"- {lab['provider']}: {lab['sharePct']}% share ({lab['totalTokensDisplay']} tokens, top model: {lab['topModel']})")

    lines += ["", "## Top Frontier Models by Intelligence Score & API Pricing (per 1M tokens)"]
    for m in (pricing.get("models") or [])[:25]:
        lines.append(
            f"- [{m['name']}]({SITE_URL}/model/{m['slug']}) ({m['provider']}, {'Open' if m.get('isOpen') else 'API'}): "
            f"Epoch Index {m.get('eciScore') or '—'} | Input {fmt_price(m.get('inputPrice'))} / Output {fmt_price(m.get('outputPrice'))} | Context {m.get('contextDisplay', '')}"
        )

    if articles:
        lines += ["", "## Recent Curated ML News & Paper Explainers"]
        for a in articles:
            link = f"{SITE_URL}/item?id={a['id']}" if a.get("id") else (a.get("url") or SITE_URL)
            lines.append(f"- [{a.get('title', '')}]({link}) ({a.get('category') or 'ml'})")

    return 200, "text/markdown; charset=utf-8", "\n".join(lines) + "\n"


def render_rss(category: str = "") -> tuple[int, str, str]:
    cat = (category or "").strip().lower()
    items = fetch_arc_articles()
    if cat:
        aliases = {cat, cat.rstrip("s")}
        if cat == "papers":
            aliases.update({"paper", "arxiv", "research"})
        elif cat == "evals":
            aliases.update({"eval", "benchmark", "benchmarks"})
        elif cat == "releases":
            aliases.update({"release", "model", "models"})
        elif cat == "systems":
            aliases.update({"system", "inference", "infra", "training"})
        elif cat == "podcasts":
            aliases.update({"podcast", "audio", "interview"})
        elif cat == "education":
            aliases.update({"edu", "learn", "tutorial", "video", "guide", "course"})
        elif cat in ("opinion", "opinions"):
            aliases.update({"opinion", "opinions", "essay", "essays", "commentary"})
        items = [
            a for a in items
            if (str(a.get("category") or "").lower() in aliases)
            or any(str(t).lower() in aliases for t in (a.get("tags") or []))
        ]
    items = items[:50]
    title = f"{SITE_NAME} — {cat.title()} RSS" if cat else f"{SITE_NAME} — Daily ML Papers, Opinions, Podcasts & Live Evals"
    self_path = f"/rss/{cat}" if cat else "/rss"
    now_rfc = email.utils.formatdate(time.time(), usegmt=True)
    xml_items = []
    for a in items:
        t = a.get("title") or "ML News Story"
        url = a.get("url") or (f"{SITE_URL}/item?id={a['id']}" if a.get("id") else SITE_URL)
        disc = f"{SITE_URL}/item?id={a['id']}" if a.get("id") else url
        ts = int(a.get("time") or time.time())
        pub = email.utils.formatdate(ts, usegmt=True)
        desc = a.get("summary") or a.get("source") or "Curated machine learning news and paper explainers on ML News."
        xml_items.append(
            f"  <item>\n"
            f"    <title>{esc(t)}</title>\n"
            f"    <link>{esc(url)}</link>\n"
            f"    <guid isPermaLink=\"false\">mlnews-{esc(a.get('id') or slugify(t))}</guid>\n"
            f"    <comments>{esc(disc)}</comments>\n"
            f"    <pubDate>{pub}</pubDate>\n"
            f"    <description>{esc(desc)}</description>\n"
            f"  </item>"
        )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "<channel>\n"
        f"  <title>{esc(title)}</title>\n"
        f"  <link>{esc(SITE_URL)}/</link>\n"
        f"  <atom:link href=\"{esc(SITE_URL + self_path)}\" rel=\"self\" type=\"application/rss+xml\"/>\n"
        "  <description>Daily machine learning papers, visual explainers, live LLM evals, OpenRouter traffic, and model pricing.</description>\n"
        "  <language>en-us</language>\n"
        f"  <lastBuildDate>{now_rfc}</lastBuildDate>\n"
        + "\n".join(xml_items)
        + "\n</channel>\n</rss>\n"
    )
    return 200, "application/rss+xml; charset=utf-8", xml


def render_evals_hub(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    data = ml_mod.query_all_evals(conn, range_key="1y")
    evals = data.get("evals") or []
    rows_html = []
    ld_items = []
    for i, ev in enumerate(evals, 1):
        ld = ev.get("leader") or {}
        op = ev.get("openLeader") or {}
        open_str = f'<a href="/model/{esc(op.get("modelSlug", ""))}">{esc(op.get("modelName", ""))}</a> ({esc(op.get("scoreDisplay", ""))})' if op.get("modelName") else "—"
        rows_html.append(
            f"<tr>"
            f"<td><a href=\"/eval/{esc(ev['slug'])}\"><strong>{esc(ev['shortName'])}</strong></a>"
            f"<div style=\"font-size:12.5px;color:#68645a\">{esc(ev['category'])} · {esc(ev.get('testsLabel') or '')}</div></td>"
            f"<td><a href=\"/model/{esc(ld.get('modelSlug', ''))}\">{esc(ld.get('modelName', '—'))}</a>"
            f" <span class=\"seo-pill\">{esc(ld.get('provider', ''))}</span></td>"
            f"<td class=\"num\"><strong>{esc(ld.get('scoreDisplay', '—'))}</strong></td>"
            f"<td>{open_str}</td>"
            f"<td class=\"num\">{esc(ev.get('periodDeltaDisplay') or '—')}</td>"
            f"</tr>"
        )
        ld_items.append({"@type": "ListItem", "position": i, "name": ev["shortName"], "url": f"{SITE_URL}/eval/{ev['slug']}"})

    top_ev = evals[0] if evals else {}
    qa = [
        ("What LLM benchmarks does ML News track?", f"ML News tracks {len(evals)} curated frontier AI benchmarks from Epoch AI covering IDE coding (CursorBench, FrontierSWE), long-horizon agents (METR Horizon, APEX Agents, TerminalBench), frontier math & science (FrontierMath, GPQA Diamond), and overall capability (Epoch Index)."),
        ("Which benchmark had the most recent #1 takeover?", f"{top_ev.get('shortName', 'Frontier benchmarks')} most recently changed leadership with {(top_ev.get('leader') or {}).get('modelName', 'the current leader')} at {(top_ev.get('leader') or {}).get('scoreDisplay', '')}."),
        ("How often are benchmark leaderboards updated?", "Scores sync automatically from Epoch AI (CC BY 4.0) alongside daily model pricing and weekly OpenRouter usage telemetry."),
    ]
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / Benchmarks</div>
    <section class="seo-hero">
      <h1>Frontier LLM Benchmarks &amp; Evals Leaderboard</h1>
      <p class="seo-lead">Live scores, #1 takeovers, open-weights leaders, and plain-English explainers across {len(evals)} frontier coding, reasoning, science, and agent benchmarks.</p>
      <div class="seo-cta-row">
        <a class="seo-btn" href="/">Open Interactive Explorer →</a>
        <a class="seo-btn is-soft" href="/open-weights">Open-Weights Leaders</a>
        <a class="seo-btn is-soft" href="/traffic">Live OpenRouter Traffic</a>
      </div>
    </section>
    <section class="seo-card">
      <h2>All {len(evals)} Active Benchmarks (Sorted by Most Recent Lead Change)</h2>
      <div style="overflow-x:auto">
        <table class="seo-table">
          <thead><tr><th>Benchmark</th><th>#1 Overall Leader</th><th class="num">Score</th><th>#1 Open Weights</th><th class="num">1Y Gain</th></tr></thead>
          <tbody>{''.join(rows_html)}</tbody>
        </table>
      </div>
    </section>
    <section class="seo-card">
      <h2>Quick Answers</h2>
      <dl class="seo-qa">{''.join(f'<dt>{esc(q)}</dt><dd>{esc(a)}</dd>' for q, a in qa)}</dl>
    </section>
    """
    ld = [
        _jsonld_script({"@context": "https://schema.org", "@type": "ItemList", "name": "Frontier LLM Benchmarks", "itemListElement": ld_items}),
        _faq_jsonld(qa),
    ]
    return 200, "text/html; charset=utf-8", render_shell(
        "LLM Benchmarks & Evals Leaderboard — ML News",
        f"Compare frontier LLM scores across {len(evals)} Epoch AI benchmarks including CursorBench, FrontierSWE, GPQA Diamond, FrontierMath, and Epoch Index.",
        "/evals",
        body,
        active_nav="evals",
        jsonld_blocks=ld,
    )


def render_eval_page(conn: sqlite3.Connection, ml_mod: Any, slug: str) -> tuple[int, str, str]:
    data = ml_mod.query_single_eval(conn, slug=slug, range_key="1y")
    ev = data.get("eval")
    if not ev:
        return render_not_found(f"/eval/{slug}")
    entries = data.get("entries") or []
    ex = ev.get("explainer") or {}
    leader = entries[0] if entries else {}
    open_leader = next((e for e in entries if e.get("isOpen")), None)

    rows_html = []
    for e in entries[:50]:
        badge = '<span class="seo-pill is-open">Open</span>' if e.get("isOpen") else '<span class="seo-pill">API</span>'
        meta = " · ".join(x for x in [e.get("costDisplay"), e.get("harness"), e.get("effort")] if x)
        meta_html = f'<div style="font-size:12.5px;color:#68645a">{esc(meta)}</div>' if meta else ''
        rows_html.append(
            f'<tr>'
            f'<td class="num">#{e["rank"]}</td>'
            f'<td><a href="/model/{esc(e["modelSlug"])}"><strong>{esc(e["modelName"])}</strong></a>{meta_html}</td>'
            f'<td><a href="/lab/{slugify(e["provider"])}">{esc(e["provider"])}</a> {badge}</td>'
            f'<td class="num"><strong>{esc(e["scoreDisplay"])}</strong></td>'
            f'<td class="num">{esc(fmt_date(e.get("releaseDate") or ""))}</td>'
            f'</tr>'
        )

    qa = [
        (f"What does {ev['shortName']} test?", ex.get("plainEnglish") or ev.get("description") or f"{ev['shortName']} evaluates frontier AI capability in {ev['category']}."),
        (f"Which model is #1 on {ev['shortName']}?", f"{leader.get('modelName', 'The current leader')} by {leader.get('provider', 'its lab')} leads {ev['shortName']} with a score of {leader.get('scoreDisplay', 'N/A')}." + (f" The top open-weights model is {open_leader['modelName']} ({open_leader['scoreDisplay']})." if open_leader else "")),
        (f"How is {ev['shortName']} graded?", ex.get("howGraded") or "Models are evaluated under standardized harness prompts and scored against automated verification suites."),
    ]
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / <a href="/evals">Benchmarks</a> / {esc(ev['shortName'])}</div>
    <section class="seo-hero">
      <div style="margin-bottom:8px"><span class="seo-pill is-indigo">{esc(ev['category'])}</span></div>
      <h1>{esc(ev['name'])} Leaderboard &amp; Explainer</h1>
      <p class="seo-lead">{esc(ex.get('plainEnglish') or ev.get('description') or '')}</p>
      <div class="seo-cta-row">
        <a class="seo-btn" href="/?eval={quote(slug)}">Inspect Interactive Chart &amp; Visual Slides →</a>
        <a class="seo-btn is-soft" href="/evals">All 20 Benchmarks</a>
      </div>
    </section>
    <div class="seo-kpis">
      <div class="seo-kpi"><div class="seo-kpi-v">{esc(leader.get('scoreDisplay', '—'))}</div><div class="seo-kpi-k">#1 Overall · {esc(leader.get('modelName', '—'))}</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{esc(open_leader.get('scoreDisplay', '—') if open_leader else '—')}</div><div class="seo-kpi-k">#1 Open Weights · {esc(open_leader.get('modelName', 'None yet') if open_leader else 'None yet')}</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{len(entries)}</div><div class="seo-kpi-k">Evaluated Models Ranked</div></div>
    </div>
    <section class="seo-card">
      <h2>Top Models on {esc(ev['shortName'])}</h2>
      <div style="overflow-x:auto">
        <table class="seo-table">
          <thead><tr><th class="num">Rank</th><th>Model</th><th>Lab / Access</th><th class="num">Score</th><th class="num">Release</th></tr></thead>
          <tbody>{''.join(rows_html)}</tbody>
        </table>
      </div>
    </section>
    <section class="seo-card">
      <h2>Quick Answers</h2>
      <dl class="seo-qa">{''.join(f'<dt>{esc(q)}</dt><dd>{esc(a)}</dd>' for q, a in qa)}</dl>
    </section>
    """
    ld = [
        _jsonld_script({"@context": "https://schema.org", "@type": "Dataset", "name": f"{ev['name']} Benchmark Leaderboard", "url": f"{SITE_URL}/eval/{slug}", "description": ex.get("plainEnglish") or ev.get("description") or ""}),
        _faq_jsonld(qa),
    ]
    return 200, "text/html; charset=utf-8", render_shell(
        f"{ev['shortName']} Leaderboard & Explainer — ML News",
        f"{leader.get('modelName', '')} leads {ev['shortName']} at {leader.get('scoreDisplay', '')}. Live scores across {len(entries)} models plus plain-English benchmark explainer.",
        f"/eval/{slug}",
        body,
        active_nav="evals",
        jsonld_blocks=ld,
    )


def render_open_weights_hub(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    data = ml_mod.query_all_evals(conn, range_key="1y")
    evals = [e for e in (data.get("evals") or []) if e.get("openLeader")]
    rows_html = []
    for ev in evals:
        op = ev["openLeader"]
        ld = ev.get("leader") or {}
        rows_html.append(
            f"<tr>"
            f"<td><a href=\"/eval/{esc(ev['slug'])}\"><strong>{esc(ev['shortName'])}</strong></a>"
            f"<div style=\"font-size:12.5px;color:#68645a\">{esc(ev['category'])}</div></td>"
            f"<td><a href=\"/model/{esc(op.get('modelSlug', ''))}\"><strong>{esc(op.get('modelName', ''))}</strong></a>"
            f" <span class=\"seo-pill is-open\">{esc(op.get('provider', ''))}</span></td>"
            f"<td class=\"num\"><strong>{esc(op.get('scoreDisplay', ''))}</strong></td>"
            f"<td>{esc(ld.get('modelName', '—'))} ({esc(ld.get('scoreDisplay', '—'))})</td>"
            f"</tr>"
        )
    qa = [
        ("What are the top open-weights LLMs right now?", "DeepSeek, Qwen, Meta Llama, GLM (Z.ai), Moonshot Kimi, and Mistral lead open-weights benchmarks across coding, math, and general reasoning — often matching proprietary API models at a fraction of the cost."),
        ("How close are open-weights models to closed frontier APIs?", f"Across {len(evals)} active benchmarks tracked on ML News, open-weights models regularly sit within a few points of proprietary #1 leaders and serve over half of weekly OpenRouter token volume."),
    ]
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / Open Weights</div>
    <section class="seo-hero">
      <h1>Best Open-Weights LLMs Leaderboard</h1>
      <p class="seo-lead">The #1 open-weights model on every frontier coding, reasoning, math, science, and agent benchmark — compared directly against the proprietary #1 leader.</p>
      <div class="seo-cta-row">
        <a class="seo-btn" href="/">Filter Open Weights Live →</a>
        <a class="seo-btn is-soft" href="/pricing">Open-Model API Pricing</a>
      </div>
    </section>
    <section class="seo-card">
      <h2>Open-Weights #1 Leaders Across {len(evals)} Benchmarks</h2>
      <div style="overflow-x:auto">
        <table class="seo-table">
          <thead><tr><th>Benchmark</th><th>#1 Open-Weights Model</th><th class="num">Open Score</th><th>Overall #1 Comparison</th></tr></thead>
          <tbody>{''.join(rows_html)}</tbody>
        </table>
      </div>
    </section>
    <section class="seo-card">
      <h2>Quick Answers</h2>
      <dl class="seo-qa">{''.join(f'<dt>{esc(q)}</dt><dd>{esc(a)}</dd>' for q, a in qa)}</dl>
    </section>
    """
    return 200, "text/html; charset=utf-8", render_shell(
        "Best Open-Weights LLMs Leaderboard — ML News",
        f"Compare the top open-weights AI models (DeepSeek, Qwen, Meta, GLM, Kimi, Mistral) across {len(evals)} frontier benchmarks.",
        "/open-weights",
        body,
        active_nav="open",
        jsonld_blocks=[_faq_jsonld(qa)],
    )


def render_traffic_hub(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    data = ml_mod.query_traffic(conn, range_key="1y")
    s = data.get("summary") or {}
    labs = data.get("byLab") or []
    models = data.get("topModels") or []
    lab_rows = "".join(
        f"<tr><td><a href=\"/lab/{slugify(l['provider'])}\"><strong>{esc(l['provider'])}</strong></a></td>"
        f"<td class=\"num\"><strong>{l['sharePct']}%</strong></td>"
        f"<td class=\"num\">{esc(l['totalTokensDisplay'])}</td>"
        f"<td>{esc(l['topModel'])}</td></tr>"
        for l in labs[:15]
    )
    model_rows = "".join(
        f"<tr><td class=\"num\">#{m.get('rank', '')}</td>"
        f"<td><a href=\"/model/{esc(m.get('modelSlug') or m.get('slug') or slugify(m.get('name', '')))}\"><strong>{esc(m.get('name', ''))}</strong></a>"
        f" <span class=\"seo-pill\">{esc(m.get('provider', ''))}</span></td>"
        f"<td class=\"num\"><strong>{esc(m.get('totalTokensDisplay', ''))}</strong></td>"
        f"<td class=\"num\">{esc(m.get('requestsDisplay', ''))}</td></tr>"
        for m in models[:25]
    )
    top_lab = labs[0] if labs else {}
    qa = [
        ("Which AI lab has the highest LLM API traffic share on OpenRouter?", f"{top_lab.get('provider', 'DeepSeek')} currently leads weekly OpenRouter token volume with {top_lab.get('sharePct', 'N/A')}% share ({top_lab.get('totalTokensDisplay', '')} tokens)."),
        ("What workload drives the most LLM token usage?", f"{s.get('topCategory', 'Programming')} is the largest workload category ({s.get('topCategoryPct', '')}% of weekly tokens) across {s.get('totalTokensDisplay', '')} total tokens processed."),
    ]
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / OpenRouter Traffic</div>
    <section class="seo-hero">
      <h1>Live OpenRouter LLM Traffic &amp; Market Share</h1>
      <p class="seo-lead">Weekly token volume, lab market share, estimated spend share, and top production models tracked live from OpenRouter rankings.</p>
      <div class="seo-cta-row">
        <a class="seo-btn" href="/?mltab=traffic">Explore 52-Week Stacked Chart →</a>
        <a class="seo-btn is-soft" href="/pricing">Compare Token Pricing</a>
      </div>
    </section>
    <div class="seo-kpis">
      <div class="seo-kpi"><div class="seo-kpi-v">{esc(s.get('totalTokensDisplay', '—'))}</div><div class="seo-kpi-k">Weekly Tokens Routed</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{esc(s.get('totalRequestsDisplay', '—'))}</div><div class="seo-kpi-k">Weekly Requests</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{esc(s.get('topCategory', 'Coding'))} {esc(s.get('topCategoryPct', ''))}%</div><div class="seo-kpi-k">Top Workload</div></div>
    </div>
    <section class="seo-card">
      <h2>Weekly Token Share by Lab</h2>
      <div style="overflow-x:auto"><table class="seo-table"><thead><tr><th>Lab</th><th class="num">Share</th><th class="num">Tokens / wk</th><th>Top Model</th></tr></thead><tbody>{lab_rows}</tbody></table></div>
    </section>
    <section class="seo-card">
      <h2>Top Models by Weekly Token Volume</h2>
      <div style="overflow-x:auto"><table class="seo-table"><thead><tr><th class="num">Rank</th><th>Model</th><th class="num">Tokens / wk</th><th class="num">Requests</th></tr></thead><tbody>{model_rows}</tbody></table></div>
    </section>
    <section class="seo-card">
      <h2>Quick Answers</h2>
      <dl class="seo-qa">{''.join(f'<dt>{esc(q)}</dt><dd>{esc(a)}</dd>' for q, a in qa)}</dl>
    </section>
    """
    return 200, "text/html; charset=utf-8", render_shell(
        "OpenRouter LLM Traffic & Lab Market Share — ML News",
        f"Live OpenRouter weekly LLM usage: {s.get('totalTokensDisplay', '')} tokens across top AI labs and models.",
        "/traffic",
        body,
        active_nav="traffic",
        jsonld_blocks=[_faq_jsonld(qa)],
    )


def render_pricing_hub(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    data = ml_mod.query_pricing(conn, sort_by="smartest")
    models = data.get("models") or []
    rows = "".join(
        f"<tr>"
        f"<td><a href=\"/model/{esc(m['slug'])}\"><strong>{esc(m['name'])}</strong></a></td>"
        f"<td><a href=\"/lab/{slugify(m['provider'])}\">{esc(m['provider'])}</a> {'<span class=\"seo-pill is-open\">Open</span>' if m.get('isOpen') else '<span class=\"seo-pill\">API</span>'}</td>"
        f"<td class=\"num\">{fmt_price(m.get('inputPrice'))} / {fmt_price(m.get('outputPrice'))}</td>"
        f"<td class=\"num\">{esc(m.get('contextDisplay', '—'))}</td>"
        f"<td class=\"num\"><strong>{esc(m.get('eciScore') if m.get('eciScore') is not None else '—')}</strong></td>"
        f"</tr>"
        for m in models[:80]
    )
    qa = [
        ("How are LLM API prices normalized on ML News?", "All API prices are shown per 1 million input tokens and per 1 million output tokens, synced live from OpenRouter's model catalog alongside Epoch Index capability scores."),
        ("Can I compare price vs intelligence across open and closed models?", "Yes — click into the interactive Pricing explorer on ML News to sort by cheapest blended price, highest Epoch Index intelligence score, largest context window, or open-weights only."),
    ]
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / API Pricing</div>
    <section class="seo-hero">
      <h1>Live LLM API Pricing Comparison (per 1M Tokens)</h1>
      <p class="seo-lead">Compare real-time input, output, and cached token pricing against Epoch Index intelligence scores across {len(models)} live LLM APIs.</p>
      <div class="seo-cta-row">
        <a class="seo-btn" href="/?mltab=pricing">Sort &amp; Filter Pricing Live →</a>
        <a class="seo-btn is-soft" href="/evals">Compare Benchmark Scores</a>
      </div>
    </section>
    <section class="seo-card">
      <h2>Frontier LLM API Pricing &amp; Capability Table</h2>
      <div style="overflow-x:auto">
        <table class="seo-table">
          <thead><tr><th>Model</th><th>Lab / Access</th><th class="num">In / Out (1M)</th><th class="num">Context</th><th class="num">Epoch Index</th></tr></thead>
          <tbody>{rows}</tbody>
        </table>
      </div>
    </section>
    <section class="seo-card">
      <h2>Quick Answers</h2>
      <dl class="seo-qa">{''.join(f'<dt>{esc(q)}</dt><dd>{esc(a)}</dd>' for q, a in qa)}</dl>
    </section>
    """
    return 200, "text/html; charset=utf-8", render_shell(
        "LLM API Pricing Comparison (per 1M Tokens) — ML News",
        f"Live input/output token pricing and Epoch Index scores for {len(models)} frontier AI models.",
        "/pricing",
        body,
        active_nav="pricing",
        jsonld_blocks=[_faq_jsonld(qa)],
    )


def render_releases_hub(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    data = ml_mod.query_releases(conn)
    rels = data.get("releases") or []
    rows_list = []
    for r in rels[:60]:
        desc = (r.get("description") or "")[:150]
        desc_html = f'<div style="font-size:13px;color:#68645a">{esc(desc)}</div>' if desc else ''
        tags_html = "".join(f'<span class="seo-pill" style="margin-right:4px">{esc(t)}</span>' for t in (r.get("tags") or [])[:4])
        rows_list.append(
            f'<tr>'
            f'<td><a href="/model/{esc(r["slug"])}"><strong>{esc(r["name"])}</strong></a>{desc_html}</td>'
            f'<td><a href="/lab/{slugify(r["provider"])}">{esc(r["provider"])}</a></td>'
            f'<td>{tags_html}</td>'
            f'<td class="num">{esc(fmt_date(r.get("createdDate") or ""))}</td>'
            f'</tr>'
        )
    rows = "".join(rows_list)
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / Model Releases</div>
    <section class="seo-hero">
      <h1>Latest Frontier LLM &amp; AI Model Releases</h1>
      <p class="seo-lead">Auto-detected model launches across OpenAI, Anthropic, Google, DeepSeek, Qwen, Meta, xAI, Mistral, and open-weights labs with capability tags and API pricing.</p>
      <div class="seo-cta-row"><a class="seo-btn" href="/?mltab=releases">Filter Releases Live →</a></div>
    </section>
    <section class="seo-card">
      <h2>Newest Model Launches</h2>
      <div style="overflow-x:auto"><table class="seo-table"><thead><tr><th>Model</th><th>Lab</th><th>Capabilities</th><th class="num">Released</th></tr></thead><tbody>{rows}</tbody></table></div>
    </section>
    """
    return 200, "text/html; charset=utf-8", render_shell(
        "Latest AI & LLM Model Releases — ML News",
        "Track newly released frontier AI models, open-weights drops, context windows, and pricing on ML News.",
        "/releases",
        body,
        active_nav="releases",
    )


def render_labs_hub(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    ev_data = ml_mod.query_all_evals(conn, range_key="1y")
    evals = ev_data.get("evals") or []
    counts: dict[str, dict[str, int]] = {}
    for ev in evals:
        ld = ev.get("leader") or {}
        p = ld.get("provider")
        if p:
            counts.setdefault(p, {"wins": 0, "openWins": 0})["wins"] += 1
        op = ev.get("openLeader") or {}
        p2 = op.get("provider")
        if p2:
            counts.setdefault(p2, {"wins": 0, "openWins": 0})["openWins"] += 1
    for p in ev_data.get("providers") or []:
        counts.setdefault(p, {"wins": 0, "openWins": 0})
    sorted_labs = sorted(counts.items(), key=lambda kv: (-kv[1]["wins"], -kv[1]["openWins"], kv[0]))
    cards = "".join(
        f'<a class="seo-tile" href="/lab/{slugify(p)}">'
        f'<strong style="font-size:16px">{esc(p)}</strong>'
        f'<div style="font-size:13px;color:#68645a;margin-top:4px">#1 Overall Wins: <b>{st["wins"]}</b> · Open #1 Wins: <b>{st["openWins"]}</b></div>'
        f'</a>'
        for p, st in sorted_labs
    )
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / Labs</div>
    <section class="seo-hero">
      <h1>Frontier AI Labs Directory</h1>
      <p class="seo-lead">Compare benchmark #1 wins, evaluated models, OpenRouter usage share, and API pricing for every major AI research lab.</p>
    </section>
    <div class="seo-grid">{cards}</div>
    """
    return 200, "text/html; charset=utf-8", render_shell(
        "AI Labs Benchmark & Traffic Directory — ML News",
        "Compare OpenAI, Anthropic, Google, DeepSeek, Qwen, xAI, Meta, Mistral, and other AI labs across live benchmarks and API traffic.",
        "/labs",
        body,
        active_nav="labs",
    )


def render_lab_page(conn: sqlite3.Connection, ml_mod: Any, lab_slug: str) -> tuple[int, str, str]:
    ev_data = ml_mod.query_all_evals(conn, range_key="1y")
    matched_prov = next((p for p in (ev_data.get("providers") or []) if slugify(p) == lab_slug), None)
    if not matched_prov:
        return render_not_found(f"/lab/{lab_slug}")
    focused = ml_mod.query_all_evals(conn, range_key="1y", provider=matched_prov)
    pricing = ml_mod.query_pricing(conn, provider=matched_prov, sort_by="smartest")
    eval_rows = []
    wins = 0
    for ev in focused.get("evals") or []:
        m = ev.get("matched")
        if not m:
            continue
        if m.get("rank") == 1:
            wins += 1
        eval_rows.append(
            f"<tr><td><a href=\"/eval/{esc(ev['slug'])}\"><strong>{esc(ev['shortName'])}</strong></a></td>"
            f"<td><a href=\"/model/{esc(m.get('modelSlug', ''))}\">{esc(m.get('modelName', ''))}</a></td>"
            f"<td class=\"num\">#{m.get('rank')}</td>"
            f"<td class=\"num\"><strong>{esc(m.get('scoreDisplay', ''))}</strong></td>"
            f"<td class=\"num\">{esc(m.get('gapDisplay', ''))}</td></tr>"
        )
    price_rows = "".join(
        f"<tr><td><a href=\"/model/{esc(m['slug'])}\"><strong>{esc(m['name'])}</strong></a></td>"
        f"<td class=\"num\">{fmt_price(m.get('inputPrice'))} / {fmt_price(m.get('outputPrice'))}</td>"
        f"<td class=\"num\">{esc(m.get('contextDisplay', '—'))}</td></tr>"
        for m in (pricing.get("models") or [])[:25]
    )
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / <a href="/labs">Labs</a> / {esc(matched_prov)}</div>
    <section class="seo-hero">
      <h1>{esc(matched_prov)} — Benchmarks, Models &amp; API Pricing</h1>
      <p class="seo-lead">{esc(matched_prov)} holds #1 overall leadership on {wins} frontier benchmarks and has {len(eval_rows)} active benchmark rankings tracked on ML News.</p>
      <div class="seo-cta-row"><a class="seo-btn" href="/">Inspect {esc(matched_prov)} in Live Explorer →</a></div>
    </section>
    <section class="seo-card">
      <h2>{esc(matched_prov)} Benchmark Standings</h2>
      <div style="overflow-x:auto"><table class="seo-table"><thead><tr><th>Benchmark</th><th>Best {esc(matched_prov)} Model</th><th class="num">Rank</th><th class="num">Score</th><th class="num">vs #1</th></tr></thead><tbody>{''.join(eval_rows) or '<tr><td colspan="5">No benchmark scores recorded yet.</td></tr>'}</tbody></table></div>
    </section>
    {f'<section class="seo-card"><h2>{esc(matched_prov)} Live API Pricing</h2><div style="overflow-x:auto"><table class="seo-table"><thead><tr><th>Model</th><th class="num">In / Out (1M)</th><th class="num">Context</th></tr></thead><tbody>{price_rows}</tbody></table></div></section>' if price_rows else ''}
    """
    return 200, "text/html; charset=utf-8", render_shell(
        f"{matched_prov} LLM Benchmarks & API Pricing — ML News",
        f"Track {matched_prov} frontier model scores ({wins} #1 wins), leaderboard ranks, and live API token pricing on ML News.",
        f"/lab/{lab_slug}",
        body,
        active_nav="labs",
    )


def render_models_hub(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    rows = conn.execute(
        """
        WITH ranked AS (
            SELECT eval_slug, model_slug, model_name, provider, is_open, release_date,
                   ROW_NUMBER() OVER (PARTITION BY eval_slug ORDER BY score DESC) AS rk
            FROM eval_entries
        )
        SELECT model_slug, MAX(model_name) AS model_name, MAX(provider) AS provider,
               MAX(is_open) AS is_open, COUNT(DISTINCT eval_slug) AS eval_count,
               SUM(CASE WHEN rk = 1 THEN 1 ELSE 0 END) AS wins,
               MAX(release_date) AS rel_date
        FROM ranked
        GROUP BY model_slug
        ORDER BY wins DESC, eval_count DESC, rel_date DESC
        LIMIT 120
        """
    ).fetchall()
    tr_html = "".join(
        f"<tr>"
        f"<td><a href=\"/model/{esc(r['model_slug'])}\"><strong>{esc(r['model_name'])}</strong></a></td>"
        f"<td><a href=\"/lab/{slugify(r['provider'])}\">{esc(r['provider'])}</a> {'<span class=\"seo-pill is-open\">Open</span>' if r['is_open'] else '<span class=\"seo-pill\">API</span>'}</td>"
        f"<td class=\"num\"><strong>{r['wins']}</strong></td>"
        f"<td class=\"num\">{r['eval_count']}</td>"
        f"<td class=\"num\">{esc(fmt_date(r['rel_date'] or ''))}</td>"
        f"</tr>"
        for r in rows
    )
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / Models</div>
    <section class="seo-hero">
      <h1>Frontier AI Models Scorecard Directory</h1>
      <p class="seo-lead">Cross-benchmark scorecards, #1 wins, and live API pricing for {len(rows)} evaluated frontier and open-weights models.</p>
    </section>
    <section class="seo-card">
      <h2>Top Evaluated Models</h2>
      <div style="overflow-x:auto"><table class="seo-table"><thead><tr><th>Model</th><th>Lab / Access</th><th class="num">#1 Wins</th><th class="num">Evals</th><th class="num">Release</th></tr></thead><tbody>{tr_html}</tbody></table></div>
    </section>
    """
    return 200, "text/html; charset=utf-8", render_shell(
        "AI Models Benchmark Scorecard Directory — ML News",
        f"Explore benchmark scorecards and API pricing across {len(rows)} frontier AI models on ML News.",
        "/models",
        body,
        active_nav="models",
    )


def render_model_page(conn: sqlite3.Connection, ml_mod: Any, slug: str) -> tuple[int, str, str]:
    data = ml_mod.query_model_detail(conn, model_slug=slug)
    m = data.get("model")
    if not m:
        return render_not_found(f"/model/{slug}")
    scores = data.get("scores") or []
    pricing = data.get("pricing") or {}
    wins = sum(1 for s in scores if s.get("rank") == 1)
    rows_list = []
    for s in scores:
        tot = s.get("total") or s.get("totalModels")
        tot_part = f" / {tot}" if tot else ""
        rows_list.append(
            f'<tr>'
            f'<td><a href="/eval/{esc(s.get("evalSlug", ""))}"><strong>{esc(s.get("evalName", ""))}</strong></a>'
            f'<div style="font-size:12.5px;color:#68645a">{esc(s.get("category", ""))}</div></td>'
            f'<td class="num"><strong>#{s.get("rank", "—")}</strong>{tot_part}</td>'
            f'<td class="num"><strong>{esc(s.get("scoreDisplay", "—"))}</strong></td>'
            f'<td class="num">{esc(s.get("gapDisplay", ""))}</td>'
            f'</tr>'
        )
    rows_html = "".join(rows_list)
    qa = [
        (f"How well does {m['name']} perform on LLM benchmarks?", f"{m['name']} ({m['provider']}) is evaluated on {len(scores)} benchmarks on ML News and ranks #1 on {wins} of them."),
        (f"How much does {m['name']} API cost?", f"Input pricing is {fmt_price(pricing.get('inputPrice'))} per 1M tokens and output pricing is {fmt_price(pricing.get('outputPrice'))} per 1M tokens (context window: {pricing.get('contextDisplay') or 'N/A'})." if pricing else f"Live OpenRouter API pricing is not currently listed for {m['name']}."),
    ]
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / <a href="/models">Models</a> / {esc(m['name'])}</div>
    <section class="seo-hero">
      <div style="margin-bottom:8px"><a class="seo-pill is-indigo" href="/lab/{slugify(m['provider'])}">{esc(m['provider'])}</a> {'<span class="seo-pill is-open">Open Weights</span>' if m.get('isOpen') else '<span class="seo-pill">Proprietary API</span>'}</div>
      <h1>{esc(m['name'])} — Benchmark Scorecard &amp; Pricing</h1>
      <p class="seo-lead">Complete cross-benchmark performance across {len(scores)} Epoch AI evaluations ({wins} #1 wins) plus live API pricing.</p>
      <div class="seo-cta-row">
        <a class="seo-btn" href="/?model={quote(slug)}">Open Interactive Scorecard →</a>
        <a class="seo-btn is-soft" href="/lab/{slugify(m['provider'])}">All {esc(m['provider'])} Models</a>
      </div>
    </section>
    <div class="seo-kpis">
      <div class="seo-kpi"><div class="seo-kpi-v">{wins}</div><div class="seo-kpi-k">#1 Benchmark Wins</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{len(scores)}</div><div class="seo-kpi-k">Benchmarks Evaluated</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{fmt_price(pricing.get('inputPrice')) if pricing else '—'} / {fmt_price(pricing.get('outputPrice')) if pricing else '—'}</div><div class="seo-kpi-k">In / Out per 1M Tokens</div></div>
    </div>
    <section class="seo-card">
      <h2>{esc(m['name'])} Benchmark Results</h2>
      <div style="overflow-x:auto"><table class="seo-table"><thead><tr><th>Benchmark</th><th class="num">Rank</th><th class="num">Score</th><th class="num">vs #1</th></tr></thead><tbody>{rows_html or '<tr><td colspan="4">No benchmark entries found yet.</td></tr>'}</tbody></table></div>
    </section>
    <section class="seo-card">
      <h2>Quick Answers</h2>
      <dl class="seo-qa">{''.join(f'<dt>{esc(q)}</dt><dd>{esc(a)}</dd>' for q, a in qa)}</dl>
    </section>
    """
    return 200, "text/html; charset=utf-8", render_shell(
        f"{m['name']} Benchmarks, Scores & Pricing — ML News",
        f"{m['name']} ({m['provider']}) benchmark scorecard across {len(scores)} evals ({wins} #1 wins) and live API pricing.",
        f"/model/{slug}",
        body,
        active_nav="models",
        jsonld_blocks=[_faq_jsonld(qa)],
    )


def render_not_found(path: str) -> tuple[int, str, str]:
    body = f"""
    <section class="seo-hero">
      <h1>Page not found</h1>
      <p class="seo-lead">We couldn't find an ML News benchmark, model, or lab page at <code>{esc(path)}</code>.</p>
      <div class="seo-cta-row">
        <a class="seo-btn" href="/">Back to ML News</a>
        <a class="seo-btn is-soft" href="/evals">Browse All Benchmarks</a>
      </div>
    </section>
    """
    return 404, "text/html; charset=utf-8", render_shell("Not Found — ML News", "Page not found on ML News.", path, body)


def dispatch_seo_request(path: str, conn: sqlite3.Connection, ml_mod: Any) -> Optional[tuple[int, str, str]]:
    p = (path or "/").rstrip("/") or "/"
    if p == "/robots.txt":
        return render_robots_txt()
    if p == INDEXNOW_PATH:
        return render_indexnow_key()
    if p == "/sitemap.xml":
        return render_sitemap_xml(conn, ml_mod)
    if p == "/llms.txt":
        return render_llms_txt(conn, ml_mod)
    if p == "/llms-full.txt":
        return render_llms_full_txt(conn, ml_mod)
    if p in ("/rss", "/feed", "/feed.xml"):
        return render_rss("")
    if p.startswith("/rss/"):
        return render_rss(p.split("/rss/", 1)[1])
    if p == "/evals":
        return render_evals_hub(conn, ml_mod)
    if p.startswith("/eval/"):
        return render_eval_page(conn, ml_mod, p.split("/eval/", 1)[1])
    if p == "/open-weights":
        return render_open_weights_hub(conn, ml_mod)
    if p == "/traffic":
        return render_traffic_hub(conn, ml_mod)
    if p == "/pricing":
        return render_pricing_hub(conn, ml_mod)
    if p == "/releases":
        return render_releases_hub(conn, ml_mod)
    if p == "/labs":
        return render_labs_hub(conn, ml_mod)
    if p.startswith("/lab/"):
        return render_lab_page(conn, ml_mod, p.split("/lab/", 1)[1])
    if p == "/models":
        return render_models_hub(conn, ml_mod)
    if p.startswith("/model/"):
        return render_model_page(conn, ml_mod, p.split("/model/", 1)[1])
    return None
