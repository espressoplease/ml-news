#!/usr/bin/env python3
"""Server-rendered programmatic SEO pages, AEO (/llms.txt, /llms-full.txt),
sitemaps, robots.txt, RSS 2.0 feeds, and IndexNow for ML News (https://mlnews.fyi).

Dependency-free Python stdlib. Reads live data directly from ml.sqlite3 via
ml_service query functions and fetches curated stories from the local Arc server
(127.0.0.1:8082/articles.json) with a short in-memory cache.
"""

from __future__ import annotations

from collections import Counter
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
from typing import Any, Callable, Optional, Union
from urllib.parse import unquote, parse_qsl, quote, urlencode, urlsplit, urlunsplit

try:
    import og_cards
except Exception:
    og_cards = None  # type: ignore

log = logging.getLogger("ml-seo")

SITE_URL = os.environ.get("SITE_URL", "https://mlnews.fyi").rstrip("/")
SITE_NAME = "ML News"
SITE_EMAIL = "hi@mlnews.fyi"
REF_SOURCE = "mlnews.fyi"
SISTER_HOSTS = {
    "venturenews.fyi", "www.venturenews.fyi",
    "tradernews.fyi", "www.tradernews.fyi",
    "mlnews.fyi", "www.mlnews.fyi",
    "f1news.fyi", "www.f1news.fyi",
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



_TOPIC_ACRONYMS = {
    "ai": "AI", "ml": "ML", "llm": "LLM", "llms": "LLMs", "gpu": "GPU", "gpus": "GPUs",
    "cpu": "CPU", "tpu": "TPU", "npu": "NPU", "ev": "EV", "evs": "EVs", "etf": "ETF",
    "etfs": "ETFs", "ipo": "IPO", "vc": "VC", "pe": "PE", "fx": "FX", "fed": "Fed",
    "ecb": "ECB", "boe": "BoE", "boj": "BoJ", "bis": "BIS", "sec": "SEC", "fda": "FDA",
    "us": "US", "uk": "UK", "eu": "EU", "gdp": "GDP", "cpi": "CPI", "pce": "PCE",
    "saas": "SaaS", "b2b": "B2B", "b2c": "B2C", "api": "API", "sdk": "SDK", "rag": "RAG",
    "rl": "RL", "rlhf": "RLHF", "nlp": "NLP", "cv": "CV", "3d": "3D", "vlm": "VLM",
    "vlms": "VLMs", "moe": "MoE", "kv": "KV", "cuda": "CUDA", "fp8": "FP8", "fp4": "FP4",
    "lng": "LNG", "esg": "ESG", "defi": "DeFi", "web3": "Web3", "bci": "BCI", "dna": "DNA",
    "rna": "RNA", "m-and-a": "M&A", "r-and-d": "R&D", "glp-1": "GLP-1", "s-and-p": "S&P",
}

def format_topic_label(slug: str) -> str:
    s = (slug or "").strip().lower()
    if s in _TOPIC_ACRONYMS:
        return _TOPIC_ACRONYMS[s]
    parts = [p for p in re.split(r"[-_]+", s) if p]
    out = []
    for p in parts:
        out.append(_TOPIC_ACRONYMS.get(p, p.capitalize()))
    return " ".join(out) or s.title()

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
    url = f"http://127.0.0.1:{ARC_PORT}/articles.json?limit=600"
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
.seo-share-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:12px}
.seo-share-btn{display:inline-flex;align-items:center;gap:5px;padding:6px 12px;border-radius:8px;border:1px solid var(--line);background:#faf9f4;color:var(--ink);font:600 12.5px/1.2 -apple-system,BlinkMacSystemFont,"Inter",sans-serif;cursor:pointer;text-decoration:none}
.seo-share-btn:hover{border-color:#b9b2a2;background:#f1efe6;text-decoration:none}
.seo-list{display:grid;gap:10px}
.seo-row-card{display:flex;justify-content:space-between;align-items:flex-start;gap:14px;padding:12px 14px;border:1px solid #efece4;border-radius:10px;background:#fcfcf9}
.seo-row-title{font-weight:700;font-size:15px;line-height:1.35;margin-bottom:4px}
.seo-row-meta{display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-size:12.5px;color:var(--muted)}
.seo-sdoc-btn{display:inline-flex;align-items:center;gap:5px;padding:6px 12px;border-radius:8px;background:var(--accent-bg);color:var(--accent);border:1px solid #b8e0c9;font-weight:700;font-size:12.5px;white-space:nowrap;flex-shrink:0}
.seo-sdoc-btn:hover{background:#dff2e7;text-decoration:none}
@media (max-width:680px){.seo-hero h1{font-size:23px}.seo-table{font-size:13px}.seo-row-card{flex-direction:column}}
"""


def render_share_bar(share_url: str, tweet_text: str, markdown_summary: str) -> str:
    x_href = f"https://x.com/intent/tweet?text={quote(tweet_text)}&url={quote(share_url)}"
    return (
        '<div class="seo-share-bar">'
        f'<button type="button" class="seo-share-btn" data-copy-text="{esc(markdown_summary)}">Copy brief (Markdown)</button>'
        f'<button type="button" class="seo-share-btn" data-copy-text="{esc(share_url)}">Copy link</button>'
        f'<a class="seo-share-btn" href="{esc(x_href)}" target="_blank" rel="noopener" data-no-ref="1">Share on X ↗</a>'
        '</div>'
    )


def render_shell(
    title: str,
    description: str,
    canonical_path: str,
    body_html: str,
    active_nav: str = "",
    jsonld_blocks: Optional[list[str]] = None,
    og_image_path: str = "/og/default.png",
) -> str:
    canon = f"{SITE_URL}{canonical_path}"
    og_img = f"{SITE_URL}{og_image_path}"
    nav_items = [
        ("/", "Live Feed", ""),
        ("/today", "Today", "today"),
        ("/this-week", "This Week", "week"),
        ("/explainers", "Explainers", "explainers"),
        ("/evals", "Evals", "evals"),
        ("/open-weights", "Open Weights", "open"),
        ("/traffic", "Traffic", "traffic"),
        ("/pricing", "Pricing", "pricing"),
        ("/labs", "Labs", "labs"),
        ("/models", "Models", "models"),
        ("/compare", "Compare", "compare"),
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
<meta property="og:image" content="{esc(og_img)}?v=2">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(title)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(description)}">
<meta name="twitter:image" content="{esc(og_img)}?v=2">
<meta name="twitter:image:alt" content="{esc(title)}">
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
  <span>ML News (mlnews.fyi) · Operated by Odd Solutions Ltd · <a href="mailto:hi@allthenews.fyi">hi@allthenews.fyi</a></span>
  <span><a href="/today">Today</a> · <a href="/archive">Archive</a> · <a href="/sources">Sources</a> · <a href="/subscribe">Subscribe</a> · <a href="/this-week">This Week</a> · <a href="/explainers">Explainers</a> · <a href="/llms.txt">llms.txt</a> · <a href="https://allthenews.fyi/terms">Terms</a> · <a href="https://allthenews.fyi/privacy">Privacy</a> · <a href="https://allthenews.fyi/terms#copyright">Copyright</a></span>
</footer>
</main>
<script>
document.addEventListener('click', function(ev) {{
  var btn = ev.target && ev.target.closest ? ev.target.closest('[data-copy-text]') : null;
  if (!btn) return;
  var txt = btn.getAttribute('data-copy-text') || '';
  if (!txt || !navigator.clipboard) return;
  navigator.clipboard.writeText(txt).then(function() {{
    var orig = btn.textContent;
    btn.textContent = 'Copied!';
    setTimeout(function() {{ btn.textContent = orig; }}, 1600);
  }}).catch(function(){{}});
}});
</script>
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
        "Disallow: /saved.json",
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
        ("/2027", "0.95", "daily"),
        ("/2026", "0.95", "daily"),
        ("/today", "0.95", "hourly"),
        ("/subscribe", "0.85", "weekly"),
        ("/archive", "0.85", "daily"),
        ("/this-week", "0.95", "daily"),
        ("/explainers", "0.95", "daily"),
        ("/evals", "0.95", "daily"),
        ("/open-weights", "0.9", "daily"),
        ("/traffic", "0.9", "daily"),
        ("/pricing", "0.9", "daily"),
        ("/releases", "0.85", "daily"),
        ("/labs", "0.85", "daily"),
        ("/models", "0.85", "daily"),
        ("/compare", "0.9", "daily"),
        ("/topics", "0.85", "daily"),
        ("/sources", "0.85", "daily"),
        ("/podcasts", "0.85", "daily"),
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
    for pair in _featured_compare_pairs(conn):
        urls.append((f"/compare/{pair['slug']}", "0.8", "daily"))
    for tslug, tinfo in _top_topics(min_count=2, limit=80):
        urls.append((f"/topic/{quote(tslug)}", "0.75", "daily"))
    for sdom, sinfo in _top_sources(min_count=2, limit=100):
        urls.append((f"/source/{quote(sdom)}", "0.75", "daily"))
    for d_iso in _daily_edition_dates()[:30]:
        urls.append((f"/daily/{d_iso}", "0.75", "weekly"))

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
        f"- [2026 in Machine Learning & AI — Year in Review]({SITE_URL}/2026): Frontier eval standings across 20 benchmarks, top AI labs, open-weights leaders, OpenRouter traffic & visual paper explainers.",
        f"- [Follow & Feeds Hub (RSS, JSON Feed & Network OPML)]({SITE_URL}/subscribe) (RSS 2.0, JSON Feed 1.1 `/feed.json`, and 4-site `/network.opml` bundle)",
        f"- [Today in ML — Live Daily Briefing]({SITE_URL}/today)",
        f"- [Daily ML Briefing Archive]({SITE_URL}/archive) (permanent `/daily/YYYY-MM-DD` editions of papers, visual explainers & broad-ML opinions)",
        f"- [This Week in ML — Weekly Digest]({SITE_URL}/this-week)",
        f"- [Visual ML Paper Explainers Library (SmallDocs Concept Explainers)]({SITE_URL}/explainers)",
        f"- [All 20 LLM Benchmarks]({SITE_URL}/evals)",
        f"- [Open-Weights Frontier Leaderboard]({SITE_URL}/open-weights)",
        f"- [OpenRouter Weekly LLM Traffic & Market Share]({SITE_URL}/traffic)",
        f"- [Live LLM API Token Pricing]({SITE_URL}/pricing)",
        f"- [Recent Frontier Model Releases]({SITE_URL}/releases)",
        f"- [AI Labs Directory]({SITE_URL}/labs)",
        f"- [Models Directory]({SITE_URL}/models)",
        f"- [Head-to-Head Model Comparisons]({SITE_URL}/compare)",
        f"- [Curated ML & AI Podcasts]({SITE_URL}/podcasts) (curated researcher interviews & systems podcasts with Spotify/Apple launchers and `/rss/podcasts`)",
        f"- [Curated ML Research Topics]({SITE_URL}/topics) (`/topic/<slug>` & `/rss/topic/<slug>` across agents, robotics, inference, world models, interpretability, evals, and theory)",
        f"- [Curated ML Publications & Sources Directory]({SITE_URL}/sources) (every research lab blog, arXiv track, independent ML writer & systems newsletter curated on ML News with `/source/<domain>` archives and `/rss/source/<domain>` feeds)",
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
      {render_share_bar(f"{SITE_URL}/eval/{slug}", f"{leader.get('modelName', 'Top model')} leads {ev['shortName']} at {leader.get('scoreDisplay', '')} on ML News", f"## {ev['shortName']} Leaderboard — ML News\n- #1 Overall: **{leader.get('modelName', 'N/A')}** ({leader.get('provider', '')}) — {leader.get('scoreDisplay', '')}\n" + (f"- #1 Open Weights: **{open_leader['modelName']}** ({open_leader['provider']}) — {open_leader['scoreDisplay']}\n" if open_leader else "") + f"\nLive chart & full scores: {SITE_URL}/eval/{slug}")}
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
        og_image_path=f"/og/eval/{slug}.png",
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
        og_image_path=f"/og/lab/{lab_slug}.png",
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
    rivals = _model_compare_rivals(conn, slug, m.get("provider") or "", limit=5)
    compare_html = ""
    if rivals:
        c_links = "".join(
            f'<a class="seo-btn is-soft" href="/compare/{esc(_canonical_pair_slug(slug, r["model_slug"]))}">vs {esc(r["model_name"])}</a>'
            for r in rivals
        )
        compare_html = (
            f'<section class="seo-card"><h2>Compare {esc(m["name"])} Head-to-Head</h2>'
            f'<div class="seo-cta-row">{c_links}<a class="seo-btn is-soft" href="/compare">All Model Comparisons →</a></div>'
            f'</section>'
        )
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
    {compare_html}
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
        og_image_path=f"/og/model/{slug}.png",
    )


def _canonical_pair_slug(slug_a: str, slug_b: str) -> str:
    a, b = sorted((slug_a.strip().lower(), slug_b.strip().lower()))
    return f"{a}-vs-{b}"


def _top_comparable_models(conn: sqlite3.Connection, limit: int = 24) -> list[dict[str, Any]]:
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
        HAVING eval_count >= 5
        ORDER BY wins DESC, eval_count DESC, rel_date DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]


def _model_compare_rivals(conn: sqlite3.Connection, slug: str, provider: str, limit: int = 5) -> list[dict[str, Any]]:
    top = _top_comparable_models(conn, limit=30)
    rivals: list[dict[str, Any]] = []
    seen_prov: set[str] = set()
    # First pick top flagship from distinct rival labs
    for r in top:
        if r["model_slug"] == slug:
            continue
        p = r.get("provider") or ""
        if p == provider or p in seen_prov:
            continue
        seen_prov.add(p)
        rivals.append(r)
        if len(rivals) >= limit:
            return rivals
    # Ensure at least one top open-weights rival if not already included
    for r in top:
        if r["model_slug"] == slug or r in rivals:
            continue
        rivals.append(r)
        if len(rivals) >= limit:
            break
    return rivals


def _featured_compare_pairs(conn: sqlite3.Connection, max_pairs: int = 24) -> list[dict[str, Any]]:
    top = _top_comparable_models(conn, limit=32)
    # Pick top 1-2 flagship models per lab + top open-weights models
    selected: list[dict[str, Any]] = []
    prov_counts: dict[str, int] = {}
    for r in top:
        p = r.get("provider") or "Other"
        cap = 2 if p in ("OpenAI", "Anthropic", "Google") else 1
        if prov_counts.get(p, 0) >= cap:
            continue
        prov_counts[p] = prov_counts.get(p, 0) + 1
        selected.append(r)
        if len(selected) >= 10:
            break
    # Make sure top open-weights models are represented
    for r in top:
        if r.get("is_open") and r not in selected:
            selected.append(r)
            if len([x for x in selected if x.get("is_open")]) >= 3:
                break

    # Pre-fetch eval sets per selected model so we only feature rich matchups (>= 4 shared evals)
    eval_sets: dict[str, set[str]] = {}
    if selected:
        ph = ",".join("?" for _ in selected)
        for row in conn.execute(
            f"SELECT model_slug, eval_slug FROM eval_entries WHERE model_slug IN ({ph})",
            [m["model_slug"] for m in selected],
        ).fetchall():
            eval_sets.setdefault(row["model_slug"], set()).add(row["eval_slug"])

    pairs: list[dict[str, Any]] = []
    seen_slugs: set[str] = set()
    for i in range(len(selected)):
        for j in range(i + 1, len(selected)):
            a, b = selected[i], selected[j]
            if a.get("provider") == b.get("provider") and len(pairs) >= 6:
                continue
            shared = len(eval_sets.get(a["model_slug"], set()) & eval_sets.get(b["model_slug"], set()))
            if shared < 4:
                continue
            ps = _canonical_pair_slug(a["model_slug"], b["model_slug"])
            if ps in seen_slugs:
                continue
            seen_slugs.add(ps)
            # Keep deterministic order matching canonical slug
            left, right = (a, b) if a["model_slug"] < b["model_slug"] else (b, a)
            pairs.append({
                "slug": ps,
                "a": left,
                "b": right,
                "shared": shared,
                "priority": (left["wins"] + right["wins"]) * 3 + shared + (3 if left.get("provider") != right.get("provider") else 0),
            })
    pairs.sort(key=lambda x: (-x["priority"], -x["shared"], x["slug"]))
    return pairs[:max_pairs]


def _resolve_compare_pair(conn: sqlite3.Connection, pair_slug: str) -> Optional[tuple[str, str]]:
    raw = (pair_slug or "").strip().lower()
    if "-vs-" not in raw:
        return None
    # Split on "-vs-"; handle rare slugs containing "-vs-" by checking valid model_slugs in DB
    all_slugs = {
        r["model_slug"]
        for r in conn.execute("SELECT DISTINCT model_slug FROM eval_entries").fetchall()
    }
    idx = 0
    while True:
        pos = raw.find("-vs-", idx)
        if pos < 0:
            break
        sa = raw[:pos]
        sb = raw[pos + 4 :]
        if sa in all_slugs and sb in all_slugs and sa != sb:
            return sa, sb
        idx = pos + 4
    return None


def render_compare_hub(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    pairs = _featured_compare_pairs(conn, max_pairs=24)
    cards = []
    ld_items = []
    for idx, p in enumerate(pairs, 1):
        a, b = p["a"], p["b"]
        a_tag = "Open" if a.get("is_open") else a.get("provider", "")
        b_tag = "Open" if b.get("is_open") else b.get("provider", "")
        cards.append(
            f'<a class="seo-tile" href="/compare/{esc(p["slug"])}">'
            f'<div style="font-size:15.5px;font-weight:800;line-height:1.3">{esc(a["model_name"])} <span style="color:var(--muted);font-weight:500">vs</span> {esc(b["model_name"])}</div>'
            f'<div style="font-size:12.5px;color:var(--muted);margin-top:6px">'
            f'<span class="seo-pill">{esc(a_tag)}</span> vs <span class="seo-pill">{esc(b_tag)}</span>'
            f' · <b>{p["shared"]}</b> shared evals</div>'
            f'</a>'
        )
        ld_items.append({
            "@type": "ListItem",
            "position": idx,
            "name": f"{a['model_name']} vs {b['model_name']}",
            "url": f"{SITE_URL}/compare/{p['slug']}",
        })
    qa = [
        (
            "How does ML News compare AI models head-to-head?",
            "Every head-to-head comparison pairs live Epoch AI benchmark evaluations across every shared eval (coding, reasoning, math, science, and long-horizon agents) alongside live OpenRouter API input/output token pricing and context limits.",
        ),
        (
            "Which frontier models are compared most often?",
            "Popular matchups include flagship proprietary models from Anthropic, OpenAI, Google, and xAI as well as closed-vs-open comparisons against leading open-weights models like Mistral, Moonshot Kimi, DeepSeek, and Qwen.",
        ),
    ]
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / Model Compare</div>
    <section class="seo-hero">
      <div style="margin-bottom:8px"><span class="seo-pill is-indigo">{len(pairs)} Frontier Matchups</span> <span class="seo-pill is-open">Live Evals + Pricing</span></div>
      <h1>Frontier AI Model Head-to-Head Comparisons</h1>
      <p class="seo-lead">Side-by-side benchmark scorecards, exact point deltas, win tallies, and API token pricing across today's leading proprietary and open-weights LLMs.</p>
      <div class="seo-cta-row">
        <a class="seo-btn" href="/evals">All 20 Benchmarks →</a>
        <a class="seo-btn is-soft" href="/pricing">Live API Pricing</a>
        <a class="seo-btn is-soft" href="/open-weights">Open-Weights Leaders</a>
      </div>
    </section>
    <div class="seo-grid">{''.join(cards)}</div>
    <section class="seo-card" style="margin-top:18px">
      <h2>Quick Answers</h2>
      <dl class="seo-qa">{''.join(f'<dt>{esc(q)}</dt><dd>{esc(a)}</dd>' for q, a in qa)}</dl>
    </section>
    """
    ld = [
        _jsonld_script({"@context": "https://schema.org", "@type": "ItemList", "name": "AI Model Head-to-Head Comparisons", "itemListElement": ld_items}),
        _faq_jsonld(qa),
    ]
    return 200, "text/html; charset=utf-8", render_shell(
        "AI Model Head-to-Head Comparisons — Benchmarks & Pricing | ML News",
        "Compare frontier LLMs head-to-head across shared Epoch AI benchmarks, score deltas, win counts, context windows, and live API token pricing.",
        "/compare",
        body,
        active_nav="compare",
        jsonld_blocks=ld,
    )


def render_compare_page(conn: sqlite3.Connection, ml_mod: Any, pair_slug: str) -> tuple[int, str, str]:
    resolved = _resolve_compare_pair(conn, pair_slug)
    if not resolved:
        return render_not_found(f"/compare/{pair_slug}")
    sa, sb = resolved
    da = ml_mod.query_model_detail(conn, model_slug=sa)
    db = ml_mod.query_model_detail(conn, model_slug=sb)
    ma, mb = da.get("model"), db.get("model")
    if not ma or not mb:
        return render_not_found(f"/compare/{pair_slug}")

    pa = da.get("pricing") or {}
    pb = db.get("pricing") or {}
    scores_a = {s.get("evalSlug"): s for s in (da.get("scores") or []) if s.get("evalSlug")}
    scores_b = {s.get("evalSlug"): s for s in (db.get("scores") or []) if s.get("evalSlug")}
    shared_slugs = [k for k in scores_a if k in scores_b]

    a_wins = 0
    b_wins = 0
    ties = 0
    shared_rows = []
    a_best_ev: list[str] = []
    b_best_ev: list[str] = []

    def _raw_num(s: dict[str, Any]) -> Optional[float]:
        for key in ("score", "rawScore"):
            v = s.get(key)
            if isinstance(v, (int, float)):
                return float(v)
        # Fallback parse from scoreDisplay
        m_num = re.search(r"-?\d+(?:\.\d+)?", str(s.get("scoreDisplay") or ""))
        return float(m_num.group(0)) if m_num else None

    for ev_slug in shared_slugs:
        xa, xb = scores_a[ev_slug], scores_b[ev_slug]
        va, vb = _raw_num(xa), _raw_num(xb)
        delta_str = "—"
        win_badge = '<span class="seo-pill">Tie</span>'
        if va is not None and vb is not None:
            diff = va - vb
            unit = "%" if "%" in str(xa.get("scoreDisplay") or "") else " pts"
            if abs(diff) < 0.05:
                ties += 1
                delta_str = "0.0"
            elif diff > 0:
                a_wins += 1
                a_best_ev.append(f"{xa.get('evalName')} ({xa.get('scoreDisplay')} vs {xb.get('scoreDisplay')})")
                delta_str = f"+{diff:.1f}{unit}"
                win_badge = f'<span class="seo-pill is-open">{esc(ma["name"])}</span>'
            else:
                b_wins += 1
                b_best_ev.append(f"{xb.get('evalName')} ({xb.get('scoreDisplay')} vs {xa.get('scoreDisplay')})")
                delta_str = f"{diff:.1f}{unit}"
                win_badge = f'<span class="seo-pill is-indigo">{esc(mb["name"])}</span>'
        shared_rows.append(
            f'<tr>'
            f'<td><a href="/eval/{esc(ev_slug)}"><strong>{esc(xa.get("evalName") or ev_slug)}</strong></a>'
            f'<div style="font-size:12px;color:#68645a">{esc(xa.get("category") or "")}</div></td>'
            f'<td class="num"><strong>{esc(xa.get("scoreDisplay", "—"))}</strong> <span style="color:#68645a;font-size:12px">#{xa.get("rank", "—")}</span></td>'
            f'<td class="num"><strong>{esc(xb.get("scoreDisplay", "—"))}</strong> <span style="color:#68645a;font-size:12px">#{xb.get("rank", "—")}</span></td>'
            f'<td class="num">{esc(delta_str)}</td>'
            f'<td>{win_badge}</td>'
            f'</tr>'
        )

    # Price comparison
    out_a = pa.get("outputPrice")
    out_b = pb.get("outputPrice")
    price_note = "Live API pricing unavailable for one or both models."
    if isinstance(out_a, (int, float)) and isinstance(out_b, (int, float)) and out_a > 0 and out_b > 0:
        if abs(out_a - out_b) < 0.01:
            price_note = f"Both models cost {fmt_price(out_a)} per 1M output tokens."
        elif out_a < out_b:
            price_note = f"{ma['name']} is {out_b / out_a:.1f}× cheaper on output tokens ({fmt_price(out_a)} vs {fmt_price(out_b)} per 1M)."
        else:
            price_note = f"{mb['name']} is {out_a / out_b:.1f}× cheaper on output tokens ({fmt_price(out_b)} vs {fmt_price(out_a)} per 1M)."

    canon_slug = _canonical_pair_slug(sa, sb)
    leader_summary = (
        f"{ma['name']} leads {a_wins}–{b_wins}" if a_wins > b_wins
        else f"{mb['name']} leads {b_wins}–{a_wins}" if b_wins > a_wins
        else f"Tied {a_wins}–{b_wins}"
    )
    if ties:
        leader_summary += f" ({ties} tied)"

    qa = [
        (
            f"Which is better: {ma['name']} or {mb['name']}?",
            f"Across {len(shared_slugs)} shared Epoch AI benchmarks on ML News, {leader_summary}. "
            + (f"{ma['name']} stands out on {', '.join(a_best_ev[:3])}. " if a_best_ev else "")
            + (f"{mb['name']} stands out on {', '.join(b_best_ev[:3])}." if b_best_ev else ""),
        ),
        (
            f"How do {ma['name']} and {mb['name']} API prices compare?",
            f"{ma['name']} is priced at {fmt_price(pa.get('inputPrice'))} input / {fmt_price(pa.get('outputPrice'))} output per 1M tokens (context: {pa.get('contextDisplay') or 'N/A'}), while {mb['name']} is {fmt_price(pb.get('inputPrice'))} input / {fmt_price(pb.get('outputPrice'))} output per 1M tokens (context: {pb.get('contextDisplay') or 'N/A'}). {price_note}",
        ),
        (
            f"Are {ma['name']} or {mb['name']} open weights?",
            f"{ma['name']} ({ma['provider']}) is {'open weights' if ma.get('isOpen') else 'proprietary API'}, and {mb['name']} ({mb['provider']}) is {'open weights' if mb.get('isOpen') else 'proprietary API'}.",
        ),
    ]

    md_lines = [
        f"## {ma['name']} vs {mb['name']} — ML News",
        f"- Shared Benchmarks: **{leader_summary}** ({len(shared_slugs)} shared evals)",
        f"- {ma['name']} ({ma['provider']}): {fmt_price(pa.get('inputPrice'))} / {fmt_price(pa.get('outputPrice'))} per 1M tokens · {pa.get('contextDisplay') or '—'} ctx",
        f"- {mb['name']} ({mb['provider']}): {fmt_price(pb.get('inputPrice'))} / {fmt_price(pb.get('outputPrice'))} per 1M tokens · {pb.get('contextDisplay') or '—'} ctx",
        f"\nFull scorecard: {SITE_URL}/compare/{canon_slug}",
    ]
    share = render_share_bar(
        f"{SITE_URL}/compare/{canon_slug}",
        f"{ma['name']} vs {mb['name']}: {leader_summary} across {len(shared_slugs)} frontier benchmarks on ML News",
        "\n".join(md_lines),
    )

    related_pairs = [p for p in _featured_compare_pairs(conn, max_pairs=12) if p["slug"] != canon_slug][:6]
    related_html = "".join(
        f'<a class="seo-btn is-soft" href="/compare/{esc(p["slug"])}">{esc(p["a"]["model_name"])} vs {esc(p["b"]["model_name"])}</a>'
        for p in related_pairs
    )

    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / <a href="/compare">Compare</a> / {esc(ma['name'])} vs {esc(mb['name'])}</div>
    <section class="seo-hero">
      <div style="margin-bottom:8px">
        <a class="seo-pill is-open" href="/lab/{slugify(ma['provider'])}">{esc(ma['provider'])}</a>
        <span style="color:var(--muted);margin:0 4px">vs</span>
        <a class="seo-pill is-indigo" href="/lab/{slugify(mb['provider'])}">{esc(mb['provider'])}</a>
      </div>
      <h1>{esc(ma['name'])} vs {esc(mb['name'])}</h1>
      <p class="seo-lead">{esc(leader_summary)} across {len(shared_slugs)} shared Epoch AI benchmarks. {esc(price_note)}</p>
      <div class="seo-cta-row">
        <a class="seo-btn" href="/model/{esc(sa)}">{esc(ma['name'])} Scorecard</a>
        <a class="seo-btn is-soft" href="/model/{esc(sb)}">{esc(mb['name'])} Scorecard</a>
        <a class="seo-btn is-soft" href="/compare">All Comparisons</a>
      </div>
      {share}
    </section>
    <div class="seo-kpis">
      <div class="seo-kpi"><div class="seo-kpi-v">{a_wins} – {b_wins}</div><div class="seo-kpi-k">Shared Eval Wins ({esc(ma['name'])} vs {esc(mb['name'])})</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{len(shared_slugs)}</div><div class="seo-kpi-k">Shared Benchmarks Evaluated</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{fmt_price(pa.get('inputPrice'))} / {fmt_price(pa.get('outputPrice'))}</div><div class="seo-kpi-k">{esc(ma['name'])} In/Out (1M)</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{fmt_price(pb.get('inputPrice'))} / {fmt_price(pb.get('outputPrice'))}</div><div class="seo-kpi-k">{esc(mb['name'])} In/Out (1M)</div></div>
    </div>
    <section class="seo-card">
      <h2>Side-by-Side Specs &amp; Pricing</h2>
      <div style="overflow-x:auto">
        <table class="seo-table">
          <thead><tr><th>Spec</th><th><a href="/model/{esc(sa)}">{esc(ma['name'])}</a></th><th><a href="/model/{esc(sb)}">{esc(mb['name'])}</a></th></tr></thead>
          <tbody>
            <tr><td>Lab</td><td><a href="/lab/{slugify(ma['provider'])}">{esc(ma['provider'])}</a></td><td><a href="/lab/{slugify(mb['provider'])}">{esc(mb['provider'])}</a></td></tr>
            <tr><td>Access</td><td>{'<span class="seo-pill is-open">Open Weights</span>' if ma.get('isOpen') else '<span class="seo-pill">Proprietary API</span>'}</td><td>{'<span class="seo-pill is-open">Open Weights</span>' if mb.get('isOpen') else '<span class="seo-pill">Proprietary API</span>'}</td></tr>
            <tr><td>Input / Output (1M)</td><td>{fmt_price(pa.get('inputPrice'))} / {fmt_price(pa.get('outputPrice'))}</td><td>{fmt_price(pb.get('inputPrice'))} / {fmt_price(pb.get('outputPrice'))}</td></tr>
            <tr><td>Context Window</td><td>{esc(pa.get('contextDisplay') or '—')}</td><td>{esc(pb.get('contextDisplay') or '—')}</td></tr>
            <tr><td>Evaluated Benchmarks</td><td>{len(scores_a)}</td><td>{len(scores_b)}</td></tr>
          </tbody>
        </table>
      </div>
    </section>
    <section class="seo-card">
      <h2>Shared Benchmark Comparison ({len(shared_slugs)} Evals)</h2>
      <div style="overflow-x:auto">
        <table class="seo-table">
          <thead><tr><th>Benchmark</th><th class="num">{esc(ma['name'])}</th><th class="num">{esc(mb['name'])}</th><th class="num">Delta (A−B)</th><th>Leader</th></tr></thead>
          <tbody>{''.join(shared_rows) or '<tr><td colspan="5">No overlapping benchmarks evaluated yet.</td></tr>'}</tbody>
        </table>
      </div>
    </section>
    <section class="seo-card">
      <h2>Quick Answers</h2>
      <dl class="seo-qa">{''.join(f'<dt>{esc(q)}</dt><dd>{esc(a)}</dd>' for q, a in qa)}</dl>
    </section>
    {f'<section class="seo-card"><h2>More Frontier Model Comparisons</h2><div class="seo-cta-row">{related_html}</div></section>' if related_html else ''}
    """
    return 200, "text/html; charset=utf-8", render_shell(
        f"{ma['name']} vs {mb['name']} — Benchmarks & Pricing Comparison | ML News",
        f"Head-to-head comparison of {ma['name']} ({ma['provider']}) vs {mb['name']} ({mb['provider']}): {leader_summary} across {len(shared_slugs)} shared benchmarks plus live API pricing.",
        f"/compare/{canon_slug}",
        body,
        active_nav="compare",
        jsonld_blocks=[_faq_jsonld(qa)],
    )


def _explainer_of(a: dict[str, Any]) -> str:
    return str(a.get("explainerUrl") or a.get("explainerurl") or "").strip()


def _public_explainer_articles() -> list[dict[str, Any]]:
    arts = fetch_arc_articles()
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for a in arts:
        expl = _explainer_of(a)
        if not expl.startswith("https://smalldocs.org/p/"):
            continue
        if expl in seen:
            continue
        seen.add(expl)
        out.append(a)
    out.sort(key=lambda x: int(x.get("time") or 0), reverse=True)
    return out


def render_explainers_hub(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    items = _public_explainer_articles()
    rows_html = []
    ld_items = []
    md_lines = [f"## Visual ML Paper Explainers — ML News ({SITE_URL}/explainers)", ""]
    for idx, a in enumerate(items, 1):
        title = str(a.get("title") or "ML Paper").strip()
        url = str(a.get("url") or "").strip()
        expl = _explainer_of(a)
        src = str(a.get("source") or "arXiv").strip()
        tags = [str(t) for t in (a.get("tags") or []) if str(t) not in ("paper", "eval", "release", "systems", "education", "opinion", "podcast")][:3]
        ts = int(a.get("time") or 0)
        when = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%b %d, %Y").replace(" 0", " ") if ts else ""
        discuss = f'<a href="/item?id={a["id"]}">Discuss</a>' if a.get("id") else ""
        paper_link = f'<a href="{esc(with_ref(url))}" target="_blank" rel="noopener">Original paper ({esc(src)}) ↗</a>' if url else esc(src)
        tag_pills = "".join(f'<span class="seo-pill">#{esc(t)}</span>' for t in tags)
        rows_html.append(
            '<div class="seo-row-card">'
            '<div>'
            f'<div class="seo-row-title"><a href="{esc(with_ref(expl))}" target="_blank" rel="noopener">{esc(title)}</a></div>'
            f'<div class="seo-row-meta">{paper_link}'
            + (f'<span>{esc(when)}</span>' if when else "")
            + (f'{discuss}' if discuss else "")
            + f'{tag_pills}</div>'
            '</div>'
            f'<a class="seo-sdoc-btn" href="{esc(with_ref(expl))}" target="_blank" rel="noopener">Concept Explainer</a>'
            '</div>'
        )
        ld_items.append({"@type": "ListItem", "position": idx, "name": title, "url": expl})
        if idx <= 10:
            md_lines.append(f"- **{title}** — [Visual Explainer]({expl}) · [Paper]({url})")
    md_lines.append(f"\nFull library: {SITE_URL}/explainers")
    share = render_share_bar(
        f"{SITE_URL}/explainers",
        f"{len(items)} free ground-up ML paper concept explainers on ML News (mlnews.fyi/explainers)",
        "\n".join(md_lines),
    )
    qa = [
        ("What are ML News Visual Paper Explainers?", f"Every newly published arXiv machine learning paper on ML News is paired with a free, plain-English SmallDocs concept explainer with simple Mermaid diagrams ({len(items)} guides live now) covering the core problem, method diagram, results, and intuition in plain English."),
        ("Which ML domains are covered?", "Coverage spans broad machine learning beyond LLMs: robotics & control, computer vision & world models, statistical ML & theory, bio/scientific ML, inference systems, and interpretability."),
    ]
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / Visual Paper Explainers</div>
    <section class="seo-hero">
      <div style="margin-bottom:8px"><span class="seo-pill is-open">Updated Daily</span> <span class="seo-pill is-indigo">{len(items)} Free Interactive Decks</span></div>
      <h1>Visual ML Paper Explainers Library</h1>
      <p class="seo-lead">Dense arXiv machine learning papers distilled into clear ground-up SmallDocs concept explainers with simple Mermaid diagrams — built for mobile & desktop, free with zero sign-up.</p>
      <div class="seo-cta-row">
        <a class="seo-btn" href="/?tab=paper">Browse Papers on Live Feed →</a>
        <a class="seo-btn is-soft" href="/this-week">This Week in ML</a>
      </div>
      {share}
    </section>
    <section class="seo-card">
      <h2>All {len(items)} Public Visual Explainers</h2>
      <div class="seo-list">{''.join(rows_html) or '<p>Visual explainers are syncing now — check back in a moment.</p>'}</div>
    </section>
    <section class="seo-card">
      <h2>Quick Answers</h2>
      <dl class="seo-qa">{''.join(f'<dt>{esc(q)}</dt><dd>{esc(a)}</dd>' for q, a in qa)}</dl>
    </section>
    """
    ld = [
        _jsonld_script({"@context": "https://schema.org", "@type": "ItemList", "name": "Visual ML Paper Explainers", "itemListElement": ld_items}),
        _faq_jsonld(qa),
    ]
    return 200, "text/html; charset=utf-8", render_shell(
        f"Visual ML Paper Explainers ({len(items)} Free Concept Guides) — ML News",
        f"Browse {len(items)} free ground-up SmallDocs concept explainers for recent arXiv machine learning papers across robotics, vision, theory, bio-ML, and LLMs.",
        "/explainers",
        body,
        active_nav="explainers",
        jsonld_blocks=ld,
        og_image_path="/og/explainers.png",
    )



def _build_topic_index() -> dict[str, dict[str, Any]]:
    skip = {"paper", "opinion", "systems", "education", "release", "podcast", "eval", "video", "ml", "news"}
    arts = fetch_arc_articles()
    topics: dict[str, dict[str, Any]] = {}
    for a in arts:
        tags = [str(t).strip().lower() for t in (a.get("tags") or []) if str(t).strip()]
        clean = [t for t in tags if t not in skip and re.match(r"^[a-z0-9][a-z0-9-]{1,48}$", t)]
        ts = int(a.get("time") or 0)
        dt = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%d") if ts else ""
        for t in set(clean):
            entry = topics.setdefault(t, {"slug": t, "label": format_topic_label(t), "articles": [], "related": Counter(), "latest_ts": 0, "latest_date": "", "explainer_count": 0})
            entry["articles"].append(a)
            if _explainer_of(a).startswith("https://smalldocs.org/p/"):
                entry["explainer_count"] += 1
            if ts > entry["latest_ts"]:
                entry["latest_ts"] = ts
                entry["latest_date"] = dt
            for other in set(clean):
                if other != t:
                    entry["related"][other] += 1
    for entry in topics.values():
        entry["articles"].sort(key=lambda x: int(x.get("time") or 0), reverse=True)
    return topics


def _top_topics(min_count: int = 2, limit: int = 80) -> list[tuple[str, dict[str, Any]]]:
    tmap = _build_topic_index()
    ranked = [(k, v) for k, v in tmap.items() if len(v["articles"]) >= min_count]
    ranked.sort(key=lambda kv: (len(kv[1]["articles"]), kv[1]["latest_ts"]), reverse=True)
    return ranked[:limit]


def render_topic_rss(slug: str) -> tuple[int, str, str]:
    tmap = _build_topic_index()
    info = tmap.get(slug)
    if not info:
        return 404, "text/plain; charset=utf-8", "Unknown topic RSS feed"
    now_rfc = email.utils.formatdate(time.time(), usegmt=True)
    xml_items = []
    for a in info["articles"][:50]:
        t = a.get("title") or "ML News Story"
        url = a.get("url") or (f"{SITE_URL}/item?id={a['id']}" if a.get("id") else SITE_URL)
        disc = f"{SITE_URL}/item?id={a['id']}" if a.get("id") else url
        ts = int(a.get("time") or time.time())
        pub = email.utils.formatdate(ts, usegmt=True)
        expl = _explainer_of(a)
        desc = f"{a.get('source') or 'ML News'} — {info['label']} coverage on ML News."
        if expl.startswith("https://smalldocs.org/p/"):
            desc += f" Concept explainer: {expl}"
        xml_items.append("\n".join([
            "  <item>",
            f"    <title>{esc(t)}</title>",
            f"    <link>{esc(url)}</link>",
            f'    <guid isPermaLink="false">{esc(url)}</guid>',
            f"    <pubDate>{esc(pub)}</pubDate>",
            f"    <comments>{esc(disc)}</comments>",
            f"    <description>{esc(desc)}</description>",
            "  </item>",
        ]))
    xml = "\n".join([
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
        "<channel>",
        f"  <title>{esc(info['label'])} — {SITE_NAME}</title>",
        f"  <link>{SITE_URL}/topic/{esc(quote(slug))}</link>",
        f'  <atom:link href="{SITE_URL}/rss/topic/{esc(quote(slug))}" rel="self" type="application/rss+xml"/>',
        f"  <description>Curated {esc(info['label'])} ML papers, visual explainers, essays, and systems guides on {SITE_NAME}.</description>",
        f"  <lastBuildDate>{esc(now_rfc)}</lastBuildDate>",
        *xml_items,
        "</channel>",
        "</rss>",
        "",
    ])
    return 200, "application/rss+xml; charset=utf-8", xml


def _collect_podcasts() -> list[dict[str, Any]]:
    articles = fetch_arc_articles()
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for a in articles:
        cat = str(a.get("category") or "").strip().lower()
        tags = [str(t).strip().lower() for t in (a.get("tags") or [])]
        url = str(a.get("url") or "").strip()
        ul = url.lower()
        is_pod = (
            cat == "podcast"
            or "podcast" in tags
            or "podcasts.apple.com" in ul
            or "open.spotify.com/episode/" in ul
            or "open.spotify.com/show/" in ul
        )
        if not is_pod:
            continue
        key = url or str(a.get("id") or a.get("title") or "")
        if key in seen:
            continue
        seen.add(key)
        title = str(a.get("title") or "Untitled Episode").strip()
        src = str(a.get("source") or "").strip()
        show = ""
        if title.upper().startswith("AI:AM"):
            show = "AI:AM"
        elif ":" in title:
            prefix = title.split(":", 1)[0].strip()
            if 3 <= len(prefix) <= 32 and len(prefix.split()) <= 5 and not prefix.lower().startswith(("a ", "the ", "how ", "why ", "what ", "ep ")):
                show = prefix
        if not show and src:
            cleaned_src = re.sub(r"\s*\((?:Apple Podcasts|Spotify|YouTube|Podcast)\)\s*$", "", src, flags=re.I).strip()
            if cleaned_src and cleaned_src.lower() not in ("youtube", "youtube.com", "apple podcasts", "spotify"):
                show = cleaned_src
        if not show:
            m_dom = re.search(r"https?://(?:www\.)?([^/]+)", url)
            show = m_dom.group(1) if m_dom else "ML Podcast"
        ts = int(a.get("time") or 0)
        date_str = datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).strftime("%b %d, %Y").replace(" 0", " ") if ts else ""
        out.append({
            "id": a.get("id"),
            "title": title,
            "url": url,
            "show": show,
            "show_slug": slugify(show),
            "source": src,
            "tags": [t for t in tags if t not in ("podcast", "paper", "opinion", "systems", "eval", "release", "education")][:3],
            "time": ts,
            "date_str": date_str,
            "spotify_url": url if "open.spotify.com/episode/" in ul else "",
            "apple_url": url if "podcasts.apple.com/" in ul else "",
        })
    out.sort(key=lambda x: x["time"], reverse=True)
    return out


def render_podcasts_hub(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    pods = _collect_podcasts()
    try:
        import podcast_resolver as _pr
        resolved = _pr.resolve_batch_cached(
            conn,
            [{"url": p["url"], "title": p["title"], "source": p["show"]} for p in pods[:80]],
            max_live_resolves=4,
        )
        for p in pods[:80]:
            r = resolved.get(p["url"])
            if r:
                if r.get("spotifyUrl"):
                    p["spotify_url"] = r["spotifyUrl"]
                if r.get("appleUrl"):
                    p["apple_url"] = r["appleUrl"]
    except Exception:
        pass
    show_counts: Counter = Counter(p["show"] for p in pods)
    top_shows = show_counts.most_common(20)
    now_ts = time.time()
    fresh_7d = sum(1 for p in pods if p["time"] >= now_ts - 7 * 86400)
    sub_copy = "Curated machine learning, AI research, robotics, and systems engineering podcasts — every episode paired with one-tap Spotify and Apple Podcasts launchers plus a dedicated RSS feed."
    show_chips = [
        f'<button type="button" class="seo-pill is-pod-filter is-active" data-show="all" style="cursor:pointer;margin:3px;padding:5px 10px;background:var(--accent);color:#fff;border-color:var(--accent)"><strong>All Shows</strong> ({len(pods)})</button>'
    ]
    for sname, scnt in top_shows:
        show_chips.append(
            f'<button type="button" class="seo-pill is-pod-filter" data-show="{esc(slugify(sname))}" style="cursor:pointer;margin:3px;padding:5px 10px">'
            f'<strong>{esc(sname)}</strong> ({scnt})</button>'
        )
    ep_cards = []
    md_lines = [f"# {SITE_NAME} — Curated Machine Learning & AI Podcasts", f"Live hub: {SITE_URL}/podcasts | RSS: {SITE_URL}/rss/podcasts", ""]
    for p in pods[:80]:
        out_url = p["url"]
        if out_url and out_url.startswith("http") and "utm_source=" not in out_url:
            sep = "&" if "?" in out_url else "?"
            out_url = f"{out_url}{sep}utm_source=mlnews.fyi&utm_medium=podcasts"
        tag_html = "".join(
            f'<a class="seo-pill" style="padding:2px 7px;font-size:11.5px" href="/topic/{esc(quote(t))}">#{esc(t)}</a>'
            for t in p["tags"]
        )
        disc_html = f'<a class="seo-share-btn" style="padding:4px 9px;font-size:12px" href="/item?id={esc(str(p["id"]))}">Discuss</a>' if p.get("id") else ""
        ext_ico = '<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="margin-left:3px;vertical-align:-1px"><path d="M7 7h10v10"/><path d="M7 17 17 7"/></svg>'
        sp_btn = (
            f'<a class="seo-share-btn" style="padding:4px 10px;font-size:12px;background:#edfbf2;border-color:#c6f0d6;color:#15803d;display:inline-flex;align-items:center" href="{esc(p["spotify_url"])}" target="_blank" rel="noopener">Spotify{ext_ico}</a>'
            if p.get("spotify_url") else ""
        )
        ap_btn = (
            f'<a class="seo-share-btn" style="padding:4px 10px;font-size:12px;background:#f5f0ff;border-color:#e2d4ff;color:#6d28d9;display:inline-flex;align-items:center" href="{esc(p["apple_url"])}" target="_blank" rel="noopener">Apple Podcasts{ext_ico}</a>'
            if p.get("apple_url") else ""
        )
        ep_cards.append(
            f'<article class="seo-row-card pod-hub-item" data-show="{esc(p["show_slug"])}" data-q="{esc((p["show"] + " " + p["title"] + " " + " ".join(p["tags"])).lower())}" style="flex-direction:column;gap:8px">'
            f'<div style="display:flex;align-items:center;justify-content:space-between;width:100%;gap:8px;flex-wrap:wrap">'
            f'<span style="font-size:12px;font-weight:700;color:var(--accent)">{esc(p["show"])}</span>'
            f'<span style="font-size:12px;color:var(--muted)">{esc(p["date_str"] or "Recent")}</span>'
            f'</div>'
            f'<div class="seo-row-title" style="margin:0"><a href="{esc(out_url or (SITE_URL + "/"))}" target="_blank" rel="noopener" style="color:var(--ink)">{esc(p["title"])}</a></div>'
            f'<div class="seo-row-meta" style="gap:6px">'
            f'{sp_btn}{ap_btn}'
            f'{disc_html}{tag_html}'
            f'</div></article>'
        )
        if len(md_lines) < 13:
            bits = [x for x in ([f"[Spotify]({p['spotify_url']})" if p.get("spotify_url") else "", f"[Apple]({p['apple_url']})" if p.get("apple_url") else ""]) if x]
            suffix = (" — " + " · ".join(bits)) if bits else ""
            md_lines.append(f"- **{p['show']}**: [{p['title']}]({p['url']}){suffix}")
    md_blob = "\n".join(md_lines)
    share_bar = render_share_bar(
        f"{SITE_URL}/podcasts",
        f"Curated Machine Learning & AI Podcasts ({len(pods)} episodes across {len(show_counts)} shows) with 1-tap Spotify & Apple links on ML News",
        md_blob,
    )
    ld = _jsonld_script({
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": f"Best Machine Learning & AI Podcasts | {SITE_NAME}",
        "url": f"{SITE_URL}/podcasts",
        "description": sub_copy,
        "mainEntity": {
            "@type": "ItemList",
            "numberOfItems": len(pods[:30]),
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": idx + 1,
                    "item": {
                        "@type": "PodcastEpisode",
                        "name": p["title"],
                        "url": p["url"] or f"{SITE_URL}/podcasts",
                        "partOfSeries": {"@type": "PodcastSeries", "name": p["show"]},
                    },
                }
                for idx, p in enumerate(pods[:30])
            ],
        },
    })
    faq = _faq_jsonld([
        (
            "What are the best machine learning and AI podcasts tracked on ML News?",
            f"ML News tracks {len(pods)} curated ML researcher interviews and technical podcasts across {len(show_counts)} shows including " + (", ".join(s for s, _ in top_shows[:6]) or "Dwarkesh Podcast, Latent Space, and No Priors") + ".",
        ),
        (
            "Can I open ML News podcast episodes directly on Spotify or Apple Podcasts?",
            "Yes. Every podcast episode on ML News and on /podcasts includes one-tap Spotify and Apple Podcasts launchers plus the original source link and discussion thread.",
        ),
        (
            "How can I subscribe to ML News podcasts via RSS?",
            f"Subscribe directly to {SITE_URL}/rss/podcasts in Feedly, Inoreader, NetNewsWire, or any RSS client.",
        ),
    ])
    filter_script = """<script>
(function(){
  var chips=document.querySelectorAll(".is-pod-filter");
  var items=document.querySelectorAll(".pod-hub-item");
  var inp=document.getElementById("pod-hub-search");
  var curShow="all";
  function apply(){
    var q=(inp&&inp.value||"").trim().toLowerCase();
    items.forEach(function(el){
      var okShow=(curShow==="all")||(el.getAttribute("data-show")===curShow);
      var okQ=(!q)||(el.getAttribute("data-q")||"").indexOf(q)!==-1;
      el.style.display=(okShow&&okQ)?"":"none";
    });
  }
  chips.forEach(function(c){
    c.addEventListener("click",function(){
      curShow=c.getAttribute("data-show")||"all";
      chips.forEach(function(x){
        var on=(x===c);
        x.classList.toggle("is-active",on);
        x.style.background=on?"var(--accent)":"";
        x.style.color=on?"#fff":"";
        x.style.borderColor=on?"var(--accent)":"";
      });
      apply();
    });
  });
  if(inp) inp.addEventListener("input",apply);
})();
</script>"""
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / Podcasts</div>
    <section class="seo-hero">
      <h1>Curated Machine Learning &amp; AI Podcasts</h1>
      <p class="seo-lead">{esc(sub_copy)}</p>
      <div class="seo-cta-row">
        <a class="seo-btn" href="/?tab=podcast">Live Podcasts Tab →</a>
        <a class="seo-btn is-soft" href="/rss/podcasts">Podcasts RSS Feed</a>
        <a class="seo-btn is-soft" href="/explainers">Paper Explainers</a>
      </div>
      {share_bar}
    </section>
    <div class="seo-kpis">
      <div class="seo-kpi"><div class="seo-kpi-v">{len(pods)}</div><div class="seo-kpi-k">Curated Episodes</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{len(show_counts)}</div><div class="seo-kpi-k">Tracked Shows</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{fresh_7d}</div><div class="seo-kpi-k">Added (7D)</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v"><a href="/rss/podcasts" style="color:inherit">/rss/podcasts</a></div><div class="seo-kpi-k">Dedicated RSS</div></div>
    </div>
    <section class="seo-card">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:10px">
        <h2 style="margin:0">Filter by Show ({len(top_shows)})</h2>
        <input id="pod-hub-search" type="search" placeholder="Filter episodes, guests, or shows…" aria-label="Filter podcast episodes" style="padding:7px 11px;border:1px solid var(--line);border-radius:8px;font:inherit;font-size:13px;min-width:0;width:100%;max-width:260px;background:#fff;color:var(--ink)">
      </div>
      <div style="display:flex;flex-wrap:wrap;gap:4px">{"".join(show_chips)}</div>
    </section>
    <section class="seo-card">
      <h2>Latest Curated Episodes ({len(pods)})</h2>
      <div class="seo-list">{"".join(ep_cards) or "<p>Fresh ML podcasts are curated daily.</p>"}</div>
    </section>
    {filter_script}
    """
    return 200, "text/html; charset=utf-8", render_shell(
        f"Best Machine Learning & AI Podcasts ({len(pods)} Curated Episodes) | {SITE_NAME}",
        sub_copy,
        "/podcasts",
        body,
        active_nav="podcasts",
        jsonld_blocks=[ld, faq],
        og_image_path="/og/podcasts.png",
    )


def render_topics_hub(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    ranked = _top_topics(min_count=2, limit=100)
    chips = "".join(
        f'<a class="seo-pill" style="margin:3px;padding:5px 10px" href="/topic/{esc(quote(slug))}">'
        f'<strong>{esc(info["label"])}</strong> ({len(info["articles"])})</a>'
        for slug, info in ranked
    )
    rows = "".join(
        f'<tr><td><a href="/topic/{esc(quote(slug))}"><strong>{esc(info["label"])}</strong></a></td>'
        f'<td>{len(info["articles"])}</td>'
        f'<td>{info["explainer_count"]}</td>'
        f'<td>{esc(info["latest_date"] or "—")}</td>'
        f'<td><a href="/rss/topic/{esc(quote(slug))}">RSS ↗</a></td></tr>'
        for slug, info in ranked[:40]
    )
    ld = _jsonld_script({
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": f"Machine Learning Research Topics | {SITE_NAME}",
        "url": f"{SITE_URL}/topics",
        "description": f"Browse {len(ranked)} curated ML research topics with visual paper explainers and dedicated RSS feeds.",
    })
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / Topics</div>
    <section class="seo-hero">
      <h1>Machine Learning Topics Directory</h1>
      <p class="seo-lead">Browse {len(ranked)} curated ML research areas—including agents, robotics, inference, world models, vision, theory, interpretability, and open weights—each with visual explainers and a dedicated RSS feed.</p>
      <div class="seo-cta-row">
        <a class="seo-btn" href="/">Open Live ML Feed →</a>
        <a class="seo-btn is-soft" href="/explainers">All Paper Explainers</a>
        <a class="seo-btn is-soft" href="/today">Today in ML</a>
      </div>
    </section>
    <div class="seo-kpis">
      <div class="seo-kpi"><div class="seo-kpi-v">{len(ranked)}</div><div class="seo-kpi-k">Active ML Topics</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{esc(ranked[0][1]["label"]) if ranked else "—"}</div><div class="seo-kpi-k">Most Active Area</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">100%</div><div class="seo-kpi-k">Per-Topic RSS Feeds</div></div>
    </div>
    <section class="seo-card">
      <h2>All ML Topics ({len(ranked)})</h2>
      <div style="display:flex;flex-wrap:wrap;gap:4px">{chips}</div>
    </section>
    <section class="seo-card">
      <h2>Topic Coverage &amp; Visual Explainers</h2>
      <div style="overflow-x:auto"><table class="seo-table"><thead><tr><th>Topic</th><th>Stories</th><th>Explainers</th><th>Latest</th><th>RSS</th></tr></thead><tbody>{rows}</tbody></table></div>
    </section>
    """
    return 200, "text/html; charset=utf-8", render_shell(
        f"ML Research Topics Directory ({len(ranked)} Areas) | {SITE_NAME}",
        f"Browse {len(ranked)} curated machine learning topics on ML News with visual paper explainers, researcher opinions, and per-topic RSS feeds.",
        "/topics",
        body,
        active_nav="topics",
        jsonld_blocks=[ld],
    )


def render_topic_page(conn: sqlite3.Connection, ml_mod: Any, raw_slug: str) -> tuple[int, str, str]:
    slug = unquote(raw_slug or "").strip().lower()
    tmap = _build_topic_index()
    info = tmap.get(slug)
    if not info:
        return render_not_found(f"/topic/{slug}")
    label = info["label"]
    arts = info["articles"]
    expl_cnt = info["explainer_count"]
    rel = [(rs, c) for rs, c in info["related"].most_common(12) if rs in tmap and len(tmap[rs]["articles"]) >= 2]
    rel_chips = "".join(
        f'<a class="seo-pill" style="margin:3px;padding:4px 9px" href="/topic/{esc(quote(rs))}">{esc(tmap[rs]["label"])} ({len(tmap[rs]["articles"])})</a>'
        for rs, _ in rel
    )

    def _row(a: dict[str, Any]) -> str:
        t = str(a.get("title") or "").strip()
        u = str(a.get("url") or "").strip()
        src = str(a.get("source") or "").strip()
        dom = _norm_source_domain(u)
        src_html = (
            f'<a href="/source/{esc(quote(dom))}" style="color:inherit;text-decoration:none;font-weight:600">{esc(src or dom)}</a>'
            if dom else f"<span>{esc(src)}</span>"
        )
        cat = str(a.get("category") or "ml").strip()
        expl = _explainer_of(a)
        discuss = f'<a href="/item?id={a["id"]}">Discuss</a>' if a.get("id") else ""
        expl_btn = (
            f'<a class="seo-sdoc-btn" href="{esc(with_ref(expl))}" target="_blank" rel="noopener">Concept Explainer</a>'
            if expl.startswith("https://smalldocs.org/p/")
            else ""
        )
        return (
            '<div class="seo-row-card"><div>'
            f'<div class="seo-row-title"><a href="{esc(with_ref(u))}" target="_blank" rel="nofollow ugc noopener">{esc(t)}</a></div>'
            f'<div class="seo-row-meta"><span class="seo-pill">{esc(cat)}</span>{src_html}{discuss}</div>'
            f'</div>{expl_btn}</div>'
        )

    md_brief = "\n".join(
        [f"## {label} — ML News", ""]
        + [
            f"- [{a.get('title', '')}]({a.get('url', '')}) ({a.get('category') or 'ml'})"
            + (f" — [Concept Explainer]({_explainer_of(a)})" if _explainer_of(a).startswith("https://smalldocs.org/p/") else "")
            for a in arts[:8]
        ]
        + [f"\nFull archive: {SITE_URL}/topic/{slug}"]
    )
    qa = [
        (f"What are the latest {label} papers and ML reads?", f"ML News tracks {len(arts)} curated {label} papers, essays, and systems guides ({expl_cnt} with ground-up concept explainers), led by: " + "; ".join(str(a.get("title") or "") for a in arts[:3]) + "."),
        (f"How can I follow {label} machine learning updates via RSS?", f"Subscribe directly to {SITE_URL}/rss/topic/{slug} or filter live on {SITE_URL}/?q={slug}."),
    ]
    col_ld = _jsonld_script({
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": f"{label} — ML Papers, Visual Explainers & Research",
        "url": f"{SITE_URL}/topic/{slug}",
        "dateModified": info["latest_date"] or datetime.date.today().isoformat(),
        "mainEntity": {
            "@type": "ItemList",
            "numberOfItems": len(arts),
            "itemListElement": [
                {"@type": "ListItem", "position": i, "name": a.get("title") or "", "url": a.get("url") or f"{SITE_URL}/topic/{slug}"}
                for i, a in enumerate(arts[:15], 1)
            ],
        },
    })
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / <a href="/topics">Topics</a> / {esc(label)}</div>
    <section class="seo-hero">
      <h1>{esc(label)} — ML Papers, Explainers &amp; Research</h1>
      <p class="seo-lead">Curated {esc(label)} arXiv papers with ground-up SmallDocs concept explainers, researcher opinions, and engineering guides on ML News.</p>
      <div class="seo-share-bar">
        <a class="seo-share-btn" href="/rss/topic/{esc(quote(slug))}">Topic RSS Feed</a>
        <a class="seo-share-btn" href="/?q={esc(quote(slug))}">Filter on Live Feed →</a>
        <button type="button" class="seo-share-btn" data-copy-text="{esc(md_brief)}">Copy Markdown Brief</button>
      </div>
    </section>
    <div class="seo-kpis">
      <div class="seo-kpi"><div class="seo-kpi-v">{len(arts)}</div><div class="seo-kpi-k">Curated Stories</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{expl_cnt}</div><div class="seo-kpi-k">Visual Explainers</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{esc(info["latest_date"] or "—")}</div><div class="seo-kpi-k">Latest Update</div></div>
    </div>
    <section class="seo-card">
      <h2>Curated {esc(label)} Coverage ({len(arts)})</h2>
      <div class="seo-list">{"".join(_row(a) for a in arts[:60])}</div>
    </section>
    {f'<section class="seo-card"><h2>Related ML Topics</h2><div style="display:flex;flex-wrap:wrap;gap:4px">{rel_chips}</div></section>' if rel_chips else ''}
    <section class="seo-card">
      <h2>Quick Answers</h2>
      <dl class="seo-qa">{"".join(f"<dt>{esc(q)}</dt><dd>{esc(a)}</dd>" for q, a in qa)}</dl>
    </section>
    """
    return 200, "text/html; charset=utf-8", render_shell(
        f"{label} — ML Papers, Visual Explainers & Research ({len(arts)} Stories) | {SITE_NAME}",
        f"Explore {len(arts)} curated {label} machine learning papers ({expl_cnt} with ground-up concept explainers), opinions, and systems guides on ML News.",
        f"/topic/{slug}",
        body,
        active_nav="topics",
        jsonld_blocks=[col_ld, _faq_jsonld(qa)],
    )


def render_today(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    arts = fetch_arc_articles()
    today_dt = datetime.date.today()
    today_iso = today_dt.isoformat()
    today_label = today_dt.strftime("%b %d, %Y").replace(" 0", " ")
    cutoff_36h = time.time() - 36 * 3600
    recent = [a for a in arts if int(a.get("time") or 0) >= cutoff_36h] or arts[:15]
    recent.sort(key=lambda x: int(x.get("time") or 0), reverse=True)

    papers = [a for a in recent if a.get("category") == "paper" or "paper" in (a.get("tags") or [])]
    explainers = [a for a in recent if _explainer_of(a).startswith("https://smalldocs.org/p/")]
    other = [a for a in recent if a not in papers]

    evals_data = ml_mod.query_all_evals(conn, range_key="1y")
    evals = evals_data.get("evals") or []
    traffic = ml_mod.query_traffic(conn, range_key="1y")
    tsum = traffic.get("summary") or {}

    def _row(a: dict[str, Any]) -> str:
        t = str(a.get("title") or "").strip()
        u = str(a.get("url") or "").strip()
        src = str(a.get("source") or "").strip()
        dom = _norm_source_domain(u)
        src_html = (
            f'<a href="/source/{esc(quote(dom))}" style="color:inherit;text-decoration:none;font-weight:600">{esc(src or dom)}</a>'
            if dom else f"<span>{esc(src)}</span>"
        )
        cat = str(a.get("category") or "ml").strip()
        expl = _explainer_of(a)
        discuss = f'<a href="/item?id={a["id"]}">Discuss</a>' if a.get("id") else ""
        expl_btn = (
            f'<a class="seo-sdoc-btn" href="{esc(with_ref(expl))}" target="_blank" rel="noopener">Concept Explainer</a>'
            if expl.startswith("https://smalldocs.org/p/")
            else ""
        )
        return (
            '<div class="seo-row-card"><div>'
            f'<div class="seo-row-title"><a href="{esc(with_ref(u))}" target="_blank" rel="nofollow ugc noopener">{esc(t)}</a></div>'
            f'<div class="seo-row-meta"><span class="seo-pill">{esc(cat)}</span>{src_html}{discuss}</div>'
            f'</div>{expl_btn}</div>'
        )

    eval_rows = []
    for ev in evals[:6]:
        ld = ev.get("leader") or {}
        op = ev.get("openLeader") or {}
        op_cell = f'<a href="/model/{esc(op.get("modelSlug", ""))}">{esc(op.get("modelName", ""))}</a> ({esc(op.get("scoreDisplay", ""))})' if op.get("modelName") else "—"
        eval_rows.append(
            f'<tr><td><a href="/eval/{esc(ev["slug"])}"><strong>{esc(ev["shortName"])}</strong></a></td>'
            f'<td><a href="/model/{esc(ld.get("modelSlug", ""))}">{esc(ld.get("modelName", "—"))}</a> ({esc(ld.get("scoreDisplay", ""))})</td>'
            f'<td>{op_cell}</td></tr>'
        )

    top_ev = evals[0] if evals else {}
    top_ld = top_ev.get("leader") or {}
    x_lines = [
        f"Today in ML ({today_label}) on ML News:",
        "",
    ]
    for i, a in enumerate(recent[:5], 1):
        ex = f" + concept explainer" if _explainer_of(a).startswith("https://smalldocs.org/p/") else ""
        x_lines.append(f"{i}/ {a.get('title')} ({a.get('category') or 'ml'}{ex})")
    if top_ev:
        x_lines.append("")
        x_lines.append(f"Latest #1 eval leader: {top_ld.get('modelName', '')} leads {top_ev.get('shortName', '')} at {top_ld.get('scoreDisplay', '')}.")
    x_lines.append(f"\nFull live briefing + visual explainers: {SITE_URL}/today")
    x_thread = "\n".join(x_lines)

    slack_lines = [f"*Today in ML ({today_label})* — {len(recent)} curated stories · {len(explainers)} visual explainers"]
    for a in recent[:6]:
        ex = f" | <{_explainer_of(a)}|Concept Explainer>" if _explainer_of(a).startswith("https://smalldocs.org/p/") else ""
        slack_lines.append(f"• <{a.get('url')}|{a.get('title')}> ({a.get('category') or 'ml'}){ex}")
    slack_lines.append(f"Full briefing: {SITE_URL}/today")
    slack_brief = "\n".join(slack_lines)

    md_brief = "\n".join(
        [f"## Today in ML ({today_label}) — ML News", ""]
        + [
            f"- [{a.get('title')}]({a.get('url')}) ({a.get('category') or 'ml'})"
            + (f" — [Concept Explainer]({_explainer_of(a)})" if _explainer_of(a).startswith("https://smalldocs.org/p/") else "")
            for a in recent[:8]
        ]
        + [f"\nLive daily briefing: {SITE_URL}/today"]
    )
    x_href = f"https://x.com/intent/tweet?text={quote(f'Today in ML ({today_label}): {len(recent)} curated papers, opinions & live evals on ML News')}&url={quote(f'{SITE_URL}/today')}"
    share_bar = (
        '<div class="seo-share-bar">'
        f'<button type="button" class="seo-share-btn" data-copy-text="{esc(x_thread)}">Copy X Thread</button>'
        f'<button type="button" class="seo-share-btn" data-copy-text="{esc(slack_brief)}">Copy Slack Brief</button>'
        f'<button type="button" class="seo-share-btn" data-copy-text="{esc(md_brief)}">Copy Markdown</button>'
        f'<a class="seo-share-btn" href="{esc(x_href)}" target="_blank" rel="noopener" data-no-ref="1">Share on X ↗</a>'
        '</div>'
    )

    qa = [
        (
            f"What are the top machine learning stories today ({today_label})?",
            f"Today's ML News briefing highlights {len(recent)} curated stories including " + "; ".join(str(a.get("title") or "") for a in recent[:4]) + ".",
        ),
        (
            "Which frontier LLM evals changed leadership most recently?",
            f"{top_ev.get('shortName', 'Frontier benchmarks')} is led by {top_ld.get('modelName', 'the current leader')} ({top_ld.get('scoreDisplay', '')}), alongside {len(evals)} live benchmarks tracked on ML News.",
        ),
    ]
    news_ld = _jsonld_script({
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": f"Today in Machine Learning — {today_label}",
        "datePublished": f"{today_iso}T09:00:00Z",
        "dateModified": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mainEntityOfPage": f"{SITE_URL}/today",
        "image": [f"{SITE_URL}/og/today.png"],
        "publisher": {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL},
    })

    ed_dates = _daily_edition_dates()
    prev_ed = next((d for d in ed_dates if d < today_iso), None)
    lucide_prev = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg>'
    lucide_cal = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 2v4"/><path d="M16 2v4"/><rect width="18" height="18" x="3" y="4" rx="2"/><path d="M3 10h18"/></svg>'
    edition_nav = (
        '<div class="seo-share-bar" style="margin-bottom:12px">'
        + (f'<a class="seo-share-btn" href="/daily/{prev_ed}">{lucide_prev}<span>Prev Edition ({esc(prev_ed)})</span></a>' if prev_ed else '')
        + f'<a class="seo-share-btn" href="/archive">{lucide_cal}<span>All Daily Editions</span></a>'
        + '</div>'
    )

    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / Today</div>
    <section class="seo-hero">
      <div style="margin-bottom:8px"><span class="seo-pill is-open">Daily Briefing</span> <span class="seo-pill">{esc(today_label)}</span></div>
      <h1>Today in Machine Learning — {esc(today_label)}</h1>
      <p class="seo-lead">Today's newly published arXiv papers with ground-up SmallDocs concept explainers, broad-ML researcher essays, systems guides, and live frontier eval leaders.</p>
      {edition_nav}
      <div class="seo-cta-row">
        <a class="seo-btn" href="/">Open Live ML Feed →</a>
        <a class="seo-btn is-soft" href="/this-week">This Week Digest</a>
        <a class="seo-btn is-soft" href="/compare">Compare Models</a>
      </div>
      {share_bar}
    </section>
    <div class="seo-kpis">
      <div class="seo-kpi"><div class="seo-kpi-v">{len(recent)}</div><div class="seo-kpi-k">Fresh Stories (Today)</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{len(explainers)}</div><div class="seo-kpi-k">Visual Explainers Ready</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{len(evals)}</div><div class="seo-kpi-k">Live Frontier Evals</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{esc(tsum.get('totalTokensDisplay') or '—')}</div><div class="seo-kpi-k">OpenRouter Weekly Tokens</div></div>
    </div>
    {f'<section class="seo-card"><h2>Papers &amp; Visual Explainers Today ({len(papers)})</h2><div class="seo-list">{"".join(_row(a) for a in papers[:10])}</div></section>' if papers else ''}
    <section class="seo-card">
      <h2>Opinions, Systems, Releases &amp; Podcasts Today ({len(other)})</h2>
      <div class="seo-list">{"".join(_row(a) for a in other[:12]) or '<p>Fresh stories sync daily at 08:35 UTC.</p>'}</div>
    </section>
    <section class="seo-card">
      <h2>Latest Frontier Eval Leaders</h2>
      <div style="overflow-x:auto"><table class="seo-table"><thead><tr><th>Benchmark</th><th>#1 Overall</th><th>#1 Open Weights</th></tr></thead><tbody>{"".join(eval_rows)}</tbody></table></div>
    </section>
    <section class="seo-card">
      <h2>Quick Answers</h2>
      <dl class="seo-qa">{"".join(f"<dt>{esc(q)}</dt><dd>{esc(a)}</dd>" for q, a in qa)}</dl>
    </section>
    {_follow_strip_html()}
    """
    return 200, "text/html; charset=utf-8", render_shell(
        f"Today in ML ({today_label}) — Papers, Visual Explainers & Live Evals | ML News",
        f"Daily machine learning briefing for {today_label}: {len(recent)} curated ML stories, {len(explainers)} ground-up paper concept explainers, and live frontier eval leaders.",
        "/today",
        body,
        active_nav="today",
        jsonld_blocks=[news_ld, _faq_jsonld(qa)],
        og_image_path="/og/today.png",
    )



def _articles_by_utc_date() -> dict[str, list[dict[str, Any]]]:
    by_day: dict[str, list[dict[str, Any]]] = {}
    today_iso = datetime.date.today().isoformat()
    for a in fetch_arc_articles():
        ts = int(a.get("time") or 0)
        if ts <= 0:
            continue
        d_iso = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).date().isoformat()
        if d_iso > today_iso:
            continue
        by_day.setdefault(d_iso, []).append(a)
    for items in by_day.values():
        items.sort(key=lambda x: int(x.get("time") or 0), reverse=True)
    return by_day


def _daily_edition_dates() -> list[str]:
    return sorted(_articles_by_utc_date().keys(), reverse=True)


def render_archive_hub(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    by_day = _articles_by_utc_date()
    dates = sorted(by_day.keys(), reverse=True)
    lucide_cal = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 2v4"/><path d="M16 2v4"/><rect width="18" height="18" x="3" y="4" rx="2"/><path d="M3 10h18"/></svg>'
    lucide_arrow = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>'
    months: dict[str, list[str]] = {}
    for d in dates:
        months.setdefault(d[:7], []).append(d)

    total_expl = 0
    sections = []
    for ym, dlist in months.items():
        try:
            ym_lbl = datetime.date.fromisoformat(ym + "-01").strftime("%B %Y")
        except Exception:
            ym_lbl = ym
        cards = []
        for d in dlist:
            arts = by_day[d]
            expl_cnt = sum(1 for a in arts if _explainer_of(a).startswith("https://smalldocs.org/p/"))
            total_expl += expl_cnt
            try:
                d_lbl = datetime.date.fromisoformat(d).strftime("%a, %b %d, %Y").replace(" 0", " ")
            except Exception:
                d_lbl = d
            lead_title = str(arts[0].get("title") or "") if arts else ""
            expl_pill = f'<span class="seo-pill is-open">{expl_cnt} visual explainers</span>' if expl_cnt else ""
            cards.append(
                f'<a class="seo-row-card" href="/daily/{esc(d)}" style="align-items:center;text-decoration:none">'
                f'<div style="min-width:0">'
                f'<div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;font-weight:700;color:var(--ink)">{lucide_cal}<span>{esc(d_lbl)}</span>'
                f'<span class="seo-pill">{len(arts)} stories</span>{expl_pill}</div>'
                f'<div style="font-size:13px;color:var(--muted);margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{esc(lead_title)}</div>'
                f'</div>'
                f'<span style="color:var(--indigo);flex-shrink:0">{lucide_arrow}</span>'
                f'</a>'
            )
        sections.append(f'<section class="seo-card"><h2>{esc(ym_lbl)} ({len(dlist)} editions)</h2><div class="seo-list">{"".join(cards)}</div></section>')

    col_ld = _jsonld_script({
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": f"Daily ML Briefing Archive — {SITE_NAME}",
        "url": f"{SITE_URL}/archive",
        "mainEntity": {
            "@type": "ItemList",
            "numberOfItems": len(dates),
            "itemListElement": [
                {"@type": "ListItem", "position": i, "name": f"ML News Daily Briefing — {d}", "url": f"{SITE_URL}/daily/{d}"}
                for i, d in enumerate(dates[:30], 1)
            ],
        },
    })
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / Archive</div>
    <section class="seo-hero">
      <div style="margin-bottom:8px"><span class="seo-pill is-open">Daily Editions</span></div>
      <h1>Daily Machine Learning Briefing Archive</h1>
      <p class="seo-lead">Browse permanent date-stamped ML News editions — every curated arXiv paper, ground-up SmallDocs concept explainer, broad-ML essay, and podcast organized by day.</p>
      <div class="seo-cta-row">
        <a class="seo-btn" href="/today">Open Today's Briefing</a>
        <a class="seo-btn is-soft" href="/explainers">All Visual Explainers</a>
        <a class="seo-btn is-soft" href="/this-week">This Week Digest</a>
      </div>
    </section>
    <div class="seo-kpis">
      <div class="seo-kpi"><div class="seo-kpi-v">{len(dates)}</div><div class="seo-kpi-k">Daily Editions</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{sum(len(v) for v in by_day.values())}</div><div class="seo-kpi-k">Curated Stories</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{total_expl}</div><div class="seo-kpi-k">Visual Explainers</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v" style="font-size:17px">{esc(dates[0] if dates else '—')}</div><div class="seo-kpi-k">Latest Edition</div></div>
    </div>
    {"".join(sections) or '<section class="seo-card"><p>No archived editions yet.</p></section>'}
    """
    return 200, "text/html; charset=utf-8", render_shell(
        f"Daily ML Briefing Archive ({len(dates)} Editions) | ML News",
        f"Browse {len(dates)} permanent daily ML News editions featuring curated arXiv papers, ground-up concept explainers, and broad-ML researcher essays.",
        "/archive",
        body,
        active_nav="today",
        jsonld_blocks=[col_ld],
        og_image_path="/og/today.png",
    )



def render_daily_edition(conn: sqlite3.Connection, ml_mod: Any, iso_date: str) -> tuple[int, str, str]:
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", iso_date or ""):
        return render_not_found(f"/daily/{iso_date}")
    try:
        dt_obj = datetime.date.fromisoformat(iso_date)
    except ValueError:
        return render_not_found(f"/daily/{iso_date}")

    by_day = _articles_by_utc_date()
    arts = by_day.get(iso_date) or []
    if not arts:
        return render_not_found(f"/daily/{iso_date}")

    dates = sorted(by_day.keys(), reverse=True)
    prev_d = next((d for d in dates if d < iso_date), None)
    next_d = next((d for d in reversed(dates) if d > iso_date), None)
    date_label = dt_obj.strftime("%b %d, %Y").replace(" 0", " ")

    papers = [a for a in arts if a.get("category") == "paper" or "paper" in (a.get("tags") or [])]
    explainers = [a for a in arts if _explainer_of(a).startswith("https://smalldocs.org/p/")]
    other = [a for a in arts if a not in papers]

    lucide_prev = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg>'
    lucide_next = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>'
    lucide_cal = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 2v4"/><path d="M16 2v4"/><rect width="18" height="18" x="3" y="4" rx="2"/><path d="M3 10h18"/></svg>'
    lucide_ext = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 7h10v10"/><path d="M7 17 17 7"/></svg>'

    def _row(a: dict[str, Any]) -> str:
        t = str(a.get("title") or "").strip()
        u = str(a.get("url") or "").strip()
        src = str(a.get("source") or "").strip()
        cat = str(a.get("category") or "ml").strip()
        expl = _explainer_of(a)
        discuss = f'<a href="/item?id={a["id"]}">Discuss</a>' if a.get("id") else ""
        expl_btn = (
            f'<a class="seo-sdoc-btn" href="{esc(with_ref(expl))}" target="_blank" rel="noopener"><span>Concept Explainer</span>{lucide_ext}</a>'
            if expl.startswith("https://smalldocs.org/p/")
            else ""
        )
        return (
            '<div class="seo-row-card"><div>'
            f'<div class="seo-row-title"><a href="{esc(with_ref(u))}" target="_blank" rel="nofollow ugc noopener">{esc(t)}</a></div>'
            f'<div class="seo-row-meta"><span class="seo-pill">{esc(cat)}</span><span>{esc(src)}</span>{discuss}</div>'
            f'</div>{expl_btn}</div>'
        )

    nav_bar = (
        '<div class="seo-share-bar" style="margin-bottom:12px">'
        + (f'<a class="seo-share-btn" href="/daily/{prev_d}">{lucide_prev}<span>{esc(prev_d)}</span></a>' if prev_d else '')
        + f'<a class="seo-share-btn" href="/archive">{lucide_cal}<span>All Editions</span></a>'
        + (f'<a class="seo-share-btn" href="/daily/{next_d}"><span>{esc(next_d)}</span>{lucide_next}</a>' if next_d else '')
        + '<a class="seo-share-btn" href="/today">Live Today</a>'
        + '</div>'
    )
    md_brief = "\n".join(
        [f"## ML News Daily Edition — {date_label}", f"Permalink: {SITE_URL}/daily/{iso_date}", ""]
        + [
            f"- [{a.get('title')}]({a.get('url')}) ({a.get('category') or 'ml'})"
            + (f" — [Concept Explainer]({_explainer_of(a)})" if _explainer_of(a).startswith("https://smalldocs.org/p/") else "")
            for a in arts[:12]
        ]
    )
    x_href = f"https://x.com/intent/tweet?text={quote(f'ML News Daily Edition ({date_label}): {len(arts)} curated papers, visual explainers & broad-ML essays')}&url={quote(f'{SITE_URL}/daily/{iso_date}')}"
    share_bar = (
        '<div class="seo-share-bar">'
        f'<button type="button" class="seo-share-btn" data-copy-text="{esc(md_brief)}">Copy Markdown Brief</button>'
        f'<button type="button" class="seo-share-btn" data-copy-text="{esc(SITE_URL + "/daily/" + iso_date)}">Copy Permalink</button>'
        f'<a class="seo-share-btn" href="{esc(x_href)}" target="_blank" rel="noopener" data-no-ref="1">Share on X</a>'
        '</div>'
    )
    news_ld = _jsonld_script({
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": f"ML News Daily Briefing — {date_label}",
        "datePublished": f"{iso_date}T09:00:00Z",
        "mainEntityOfPage": f"{SITE_URL}/daily/{iso_date}",
        "image": [f"{SITE_URL}/og/today.png"],
        "publisher": {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL},
    })
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / <a href="/archive">Archive</a> / {esc(iso_date)}</div>
    <section class="seo-hero">
      <div style="margin-bottom:8px"><span class="seo-pill is-open">Daily Edition</span> <span class="seo-pill">{esc(date_label)}</span></div>
      <h1>Machine Learning Briefing — {esc(date_label)}</h1>
      <p class="seo-lead">Permanent daily edition for {esc(date_label)}: {len(arts)} curated ML stories including {len(papers)} research papers and {len(explainers)} ground-up SmallDocs concept explainers.</p>
      {nav_bar}
      {share_bar}
    </section>
    <div class="seo-kpis">
      <div class="seo-kpi"><div class="seo-kpi-v">{len(arts)}</div><div class="seo-kpi-k">Curated Stories</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{len(papers)}</div><div class="seo-kpi-k">Research Papers</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{len(explainers)}</div><div class="seo-kpi-k">Visual Explainers</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{len(other)}</div><div class="seo-kpi-k">Opinions, Systems &amp; Pods</div></div>
    </div>
    {f'<section class="seo-card"><h2>Papers &amp; Visual Explainers ({len(papers)})</h2><div class="seo-list">{"".join(_row(a) for a in papers)}</div></section>' if papers else ''}
    {f'<section class="seo-card"><h2>Opinions, Systems, Releases &amp; Podcasts ({len(other)})</h2><div class="seo-list">{"".join(_row(a) for a in other)}</div></section>' if other else ''}
    {_follow_strip_html()}
    """
    return 200, "text/html; charset=utf-8", render_shell(
        f"ML News Daily Briefing ({date_label}) — {len(arts)} Stories & {len(explainers)} Visual Explainers | ML News",
        f"Permanent daily ML News edition for {date_label}: {len(papers)} research papers, {len(explainers)} ground-up concept explainers, and {len(other)} broad-ML opinions & podcasts.",
        f"/daily/{iso_date}",
        body,
        active_nav="today",
        jsonld_blocks=[news_ld],
        og_image_path="/og/today.png",
    )


def _norm_source_domain(url_or_dom: str) -> str:
    raw = (url_or_dom or "").strip().lower()
    if not raw:
        return ""
    try:
        host = (urlsplit(raw).hostname or "").lower() if "://" in raw else raw.split("/")[0].split(":")[0]
    except Exception:
        return ""
    for pref in ("www.", "m.", "amp."):
        if host.startswith(pref):
            host = host[len(pref):]
    if host in SISTER_HOSTS or not re.match(r"^[a-z0-9][a-z0-9.-]{2,100}\.[a-z]{2,16}$", host):
        return ""
    return host


def _build_source_index() -> dict[str, dict[str, Any]]:
    skip_tags = {"paper", "opinion", "release", "eval", "systems", "education", "podcast", "ml", "ai"}
    arts = fetch_arc_articles()
    sources: dict[str, dict[str, Any]] = {}
    for a in arts:
        dom = _norm_source_domain(str(a.get("url") or ""))
        if not dom:
            continue
        ts = int(a.get("time") or 0)
        dt = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%d") if ts else ""
        cat = str(a.get("category") or "ml").strip().lower()
        src_name = str(a.get("source") or "").strip()
        entry = sources.setdefault(dom, {
            "domain": dom,
            "names": Counter(),
            "articles": [],
            "categories": Counter(),
            "topics": Counter(),
            "explainer_count": 0,
            "latest_ts": 0,
            "latest_date": "",
        })
        if src_name and src_name.lower() != dom:
            entry["names"][src_name] += 1
        entry["articles"].append(a)
        entry["categories"][cat] += 1
        if _explainer_of(a).startswith("https://smalldocs.org/p/"):
            entry["explainer_count"] += 1
        for t in (a.get("tags") or []):
            tl = str(t).strip().lower()
            if tl and tl not in skip_tags and not tl.startswith("geo:") and re.match(r"^[a-z0-9][a-z0-9-]{1,48}$", tl):
                entry["topics"][tl] += 1
        if ts > entry["latest_ts"]:
            entry["latest_ts"] = ts
            entry["latest_date"] = dt
    for dom, entry in sources.items():
        entry["articles"].sort(key=lambda x: int(x.get("time") or 0), reverse=True)
        entry["label"] = entry["names"].most_common(1)[0][0] if entry["names"] else dom
        entry["primary_cat"] = entry["categories"].most_common(1)[0][0] if entry["categories"] else "ml"
    return sources


def _top_sources(min_count: int = 2, limit: int = 120) -> list[tuple[str, dict[str, Any]]]:
    smap = _build_source_index()
    ranked = [(k, v) for k, v in smap.items() if len(v["articles"]) >= min_count]
    ranked.sort(key=lambda kv: (len(kv[1]["articles"]), kv[1]["latest_ts"]), reverse=True)
    return ranked[:limit]


def render_source_rss(raw_domain: str) -> tuple[int, str, str]:
    dom = _norm_source_domain(raw_domain)
    smap = _build_source_index()
    info = smap.get(dom)
    if not info:
        return 404, "text/plain; charset=utf-8", "Unknown source RSS feed"
    label = info["label"]
    items_xml = []
    for a in info["articles"][:50]:
        title = str(a.get("title") or "Untitled").strip()
        link = str(a.get("url") or f"{SITE_URL}/").strip()
        comments = f"{SITE_URL}/item?id={a['id']}" if a.get("id") else SITE_URL
        ts = int(a.get("time") or time.time())
        pub_date = email.utils.formatdate(ts, usegmt=True)
        cat = str(a.get("category") or "ml").title()
        expl = _explainer_of(a)
        desc = f"{label} ({dom}) — {cat} curated on {SITE_NAME}."
        if expl.startswith("https://smalldocs.org/p/"):
            desc += f" Concept Explainer: {expl}"
        items_xml.append("\n".join([
            "    <item>",
            f"      <title>{esc(title)}</title>",
            f"      <link>{esc(link)}</link>",
            f'      <guid isPermaLink="false">{esc(link)}</guid>',
            f"      <pubDate>{esc(pub_date)}</pubDate>",
            f"      <comments>{esc(comments)}</comments>",
            f"      <description>{esc(desc)}</description>",
            "    </item>",
        ]))
    xml = "\n".join([
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
        "  <channel>",
        f"    <title>{esc(label)} ({esc(dom)}) — Curated on {SITE_NAME}</title>",
        f"    <link>{SITE_URL}/source/{esc(quote(dom))}</link>",
        f'    <atom:link href="{SITE_URL}/rss/source/{esc(quote(dom))}" rel="self" type="application/rss+xml" />',
        f"    <description>Curated ML papers, visual explainers &amp; essays from {esc(label)} ({esc(dom)}) tracked on {SITE_NAME}.</description>",
        *items_xml,
        "  </channel>",
        "</rss>",
    ])
    return 200, "application/rss+xml; charset=utf-8", xml


def render_sources_hub(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    ranked = _top_sources(min_count=2, limit=150)
    total_stories = sum(len(info["articles"]) for _, info in ranked)
    total_explainers = sum(info["explainer_count"] for _, info in ranked)
    cat_counts: Counter = Counter(info["primary_cat"] for _, info in ranked)
    lucide_rss = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 11a9 9 0 0 1 9 9"/><path d="M4 4a16 16 0 0 1 16 16"/><circle cx="5" cy="19" r="1"/></svg>'
    lucide_search = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>'
    cat_btns = [
        f'<button type="button" class="seo-pill is-src-filter" data-cat="all" style="cursor:pointer;padding:5px 10px;background:var(--accent);color:#fff;border-color:var(--accent)"><strong>All Sources</strong> ({len(ranked)})</button>'
    ]
    for cname, ccnt in cat_counts.most_common(8):
        cat_btns.append(
            f'<button type="button" class="seo-pill is-src-filter" data-cat="{esc(cname)}" style="cursor:pointer;padding:5px 10px">'
            f'<strong>{esc(cname.title())}</strong> ({ccnt})</button>'
        )
    rows = []
    for dom, info in ranked:
        fav = f"https://www.google.com/s2/favicons?domain={quote(dom)}&sz=32"
        lbl = info["label"]
        pcat = info["primary_cat"]
        sub_dom = f' <span style="color:var(--muted);font-size:12px;font-weight:400">{esc(dom)}</span>' if lbl.lower() != dom else ""
        rows.append(
            f'<tr class="src-hub-row" data-cat="{esc(pcat)}" data-q="{esc((lbl + " " + dom + " " + pcat).lower())}">'
            f'<td><a href="/source/{esc(quote(dom))}" style="display:inline-flex;align-items:center;gap:8px;text-decoration:none;color:var(--ink)">'
            f'<img src="{esc(fav)}" alt="" width="16" height="16" loading="lazy" style="border-radius:3px;flex-shrink:0">'
            f'<strong>{esc(lbl)}</strong>{sub_dom}</a></td>'
            f'<td><span class="seo-pill">{esc(pcat.title())}</span></td>'
            f'<td>{len(info["articles"])}</td>'
            f'<td>{info["explainer_count"]}</td>'
            f'<td>{esc(info["latest_date"] or "—")}</td>'
            f'<td><a href="/rss/source/{esc(quote(dom))}" style="display:inline-flex;align-items:center;gap:4px">{lucide_rss}<span>RSS</span></a></td>'
            f'</tr>'
        )
    qa = [
        ("Which machine learning blogs, labs, and research publications does ML News curate?", f"ML News tracks {len(ranked)} recurring ML research sources, frontier labs, and independent researchers—including " + ", ".join(info["label"] for _, info in ranked[:6]) + "."),
        ("Can I subscribe to a single ML researcher or lab via RSS?", f"Yes. Every source hub at {SITE_URL}/source/<domain> provides its own RSS 2.0 feed at {SITE_URL}/rss/source/<domain> with inline SmallDocs visual explainer URLs."),
    ]
    col_ld = _jsonld_script({
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": f"Best Machine Learning Blogs, Labs & Research Sources | {SITE_NAME}",
        "url": f"{SITE_URL}/sources",
        "description": f"Directory of {len(ranked)} curated ML research publications, frontier lab blogs, systems newsletters, and independent researchers tracked on {SITE_NAME}.",
    })
    filter_js = """<script>(function(){
var activeCat='all',q='';
var inp=document.getElementById('src-search-input');
var btns=document.querySelectorAll('.is-src-filter');
var rows=document.querySelectorAll('.src-hub-row');
function apply(){
  var shown=0;
  rows.forEach(function(r){
    var ok=(activeCat==='all'||r.getAttribute('data-cat')===activeCat)&&(!q||(r.getAttribute('data-q')||'').indexOf(q)!==-1);
    r.style.display=ok?'':'none';
    if(ok)shown++;
  });
  var cnt=document.getElementById('src-shown-count');
  if(cnt)cnt.textContent=shown+' publications';
}
btns.forEach(function(b){b.addEventListener('click',function(){
  activeCat=b.getAttribute('data-cat')||'all';
  btns.forEach(function(x){var on=x===b;x.style.background=on?'var(--accent)':'';x.style.color=on?'#fff':'';x.style.borderColor=on?'var(--accent)':'';});
  apply();
});});
if(inp)inp.addEventListener('input',function(){q=(inp.value||'').trim().toLowerCase();apply();});
})();</script>"""
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / Sources</div>
    <section class="seo-hero">
      <h1>Curated Machine Learning Blogs, Labs &amp; Sources</h1>
      <p class="seo-lead">Every research lab blog, arXiv track, systems engineering publication, and independent ML writer tracked on ML News—with full archives, visual explainers, and per-source RSS feeds.</p>
    </section>
    <div class="seo-kpis">
      <div class="seo-kpi"><div class="seo-kpi-v">{len(ranked)}</div><div class="seo-kpi-k">Publications</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{total_stories:,}</div><div class="seo-kpi-k">Curated Stories</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{total_explainers}</div><div class="seo-kpi-k">Visual Explainers</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">100%</div><div class="seo-kpi-k">Per-Source RSS</div></div>
    </div>
    <section class="seo-card">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:12px">
        <div style="display:flex;flex-wrap:wrap;gap:6px">{"".join(cat_btns)}</div>
        <label style="display:inline-flex;align-items:center;gap:6px;border:1px solid var(--border);border-radius:8px;padding:6px 10px;background:var(--surface)">
          {lucide_search}
          <input id="src-search-input" type="search" placeholder="Filter publications..." style="border:0;outline:0;background:transparent;color:var(--ink);font-size:13px;width:180px">
        </label>
      </div>
      <div style="font-size:12.5px;color:var(--muted);margin-bottom:10px" id="src-shown-count">{len(ranked)} publications</div>
      <div style="overflow-x:auto"><table class="seo-table"><thead><tr><th>Publication</th><th>Primary Beat</th><th>Stories</th><th>Explainers</th><th>Latest</th><th>RSS</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
    </section>
    {_follow_strip_html()}
    <section class="seo-card"><h2>Quick Answers</h2><dl class="seo-qa">{"".join(f"<dt>{esc(q)}</dt><dd>{esc(a)}</dd>" for q, a in qa)}</dl></section>
    {filter_js}
    """
    return 200, "text/html; charset=utf-8", render_shell(
        f"Best Machine Learning Blogs, Labs & Sources ({len(ranked)} Publications) | {SITE_NAME}",
        f"Directory of {len(ranked)} curated ML research publications, AI lab blogs, systems writers, and visual paper explainer tracks on ML News with dedicated RSS feeds.",
        "/sources",
        body,
        active_nav="sources",
        jsonld_blocks=[col_ld, _faq_jsonld(qa)],
    )


def render_source_page(conn: sqlite3.Connection, ml_mod: Any, raw_domain: str) -> tuple[int, str, str]:
    dom = _norm_source_domain(unquote(raw_domain or ""))
    smap = _build_source_index()
    info = smap.get(dom)
    if not info:
        return render_not_found(f"/source/{raw_domain}")
    label = info["label"]
    arts = info["articles"]
    pcat = info["primary_cat"]
    expl_cnt = info["explainer_count"]
    fav = f"https://www.google.com/s2/favicons?domain={quote(dom)}&sz=64"
    lucide_rss = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 11a9 9 0 0 1 9 9"/><path d="M4 4a16 16 0 0 1 16 16"/><circle cx="5" cy="19" r="1"/></svg>'
    lucide_copy = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>'
    lucide_ext = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg>'
    top_topics = info["topics"].most_common(10)
    topic_chips = "".join(
        f'<a class="seo-pill" style="margin:3px;padding:4px 9px" href="/topic/{esc(quote(t))}">#{esc(t)} ({c})</a>'
        for t, c in top_topics
    )
    rel_sources = [
        (od, oi) for od, oi in smap.items()
        if od != dom and oi["primary_cat"] == pcat and len(oi["articles"]) >= 2
    ]
    rel_sources.sort(key=lambda kv: (len(kv[1]["articles"]), kv[1]["latest_ts"]), reverse=True)
    rel_chips = "".join(
        f'<a class="seo-pill" style="margin:3px;padding:4px 9px" href="/source/{esc(quote(od))}">{esc(oi["label"])} ({len(oi["articles"])})</a>'
        for od, oi in rel_sources[:12]
    )

    def _row(a: dict[str, Any]) -> str:
        t = str(a.get("title") or "").strip()
        u = str(a.get("url") or "").strip()
        cat = str(a.get("category") or "ml").strip()
        ts = int(a.get("time") or 0)
        when = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%b %d, %Y").replace(" 0", " ") if ts else ""
        expl = _explainer_of(a)
        discuss = f'<a href="/item?id={a["id"]}">Discuss</a>' if a.get("id") else ""
        expl_btn = (
            f'<a class="seo-sdoc-btn" href="{esc(with_ref(expl))}" target="_blank" rel="noopener">Concept Explainer</a>'
            if expl.startswith("https://smalldocs.org/p/")
            else ""
        )
        return (
            '<div class="seo-row-card"><div>'
            f'<div class="seo-row-title"><a href="{esc(with_ref(u))}" target="_blank" rel="nofollow ugc noopener">{esc(t)}</a></div>'
            f'<div class="seo-row-meta"><span class="seo-pill">{esc(cat)}</span>'
            + (f'<span>{esc(when)}</span>' if when else "")
            + f'{discuss}</div></div>{expl_btn}</div>'
        )

    rss_url = f"{SITE_URL}/rss/source/{quote(dom)}"
    md_brief = "\n".join(
        [f"## {label} ({dom}) — Curated on {SITE_NAME}", ""]
        + [
            f"- [{a.get('title', '')}]({a.get('url', '')})"
            + (f" — [Concept Explainer]({_explainer_of(a)})" if _explainer_of(a).startswith("https://smalldocs.org/p/") else "")
            for a in arts[:8]
        ]
        + [f"\nArchive: {SITE_URL}/source/{dom} | RSS: {rss_url}"]
    )
    qa = [
        (f"What ML content from {label} ({dom}) does ML News curate?", f"ML News has curated {len(arts)} {pcat} posts and papers from {label} ({dom}) ({expl_cnt} with ground-up concept explainers), led by: " + "; ".join(str(a.get("title") or "") for a in arts[:3]) + "."),
        (f"How can I follow {label} via RSS on ML News?", f"Subscribe to {rss_url} in any RSS reader or browse all curated ML publications at {SITE_URL}/sources."),
    ]
    col_ld = _jsonld_script({
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": f"{label} ({dom}) — Curated ML Archive on {SITE_NAME}",
        "url": f"{SITE_URL}/source/{dom}",
        "dateModified": info["latest_date"] or datetime.date.today().isoformat(),
        "mainEntity": {
            "@type": "ItemList",
            "numberOfItems": len(arts),
            "itemListElement": [
                {"@type": "ListItem", "position": i, "name": a.get("title") or "", "url": a.get("url") or f"{SITE_URL}/source/{dom}"}
                for i, a in enumerate(arts[:15], 1)
            ],
        },
    })
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / <a href="/sources">Sources</a> / {esc(dom)}</div>
    <section class="seo-hero">
      <div style="display:flex;align-items:center;gap:12px;margin-bottom:8px">
        <img src="{esc(fav)}" alt="" width="32" height="32" style="border-radius:7px;border:1px solid var(--border)">
        <div>
          <h1 style="margin:0">{esc(label)}</h1>
          <div style="font-size:13px;color:var(--muted)">{esc(dom)} · Primary beat: {esc(pcat.title())}</div>
        </div>
      </div>
      <p class="seo-lead">Every curated paper, visual explainer, systems writeup, and essay from {esc(label)} ({esc(dom)}) archived on ML News.</p>
      <div class="seo-cta-row">
        <button type="button" class="seo-btn" data-copy-text="{esc(rss_url)}">{lucide_copy}<span>Copy Source RSS</span></button>
        <a class="seo-btn is-soft" href="/rss/source/{esc(quote(dom))}">{lucide_rss}<span>RSS XML</span></a>
        <a class="seo-btn is-soft" href="{esc(with_ref('https://' + dom))}" target="_blank" rel="nofollow ugc noopener"><span>Visit {esc(dom)}</span>{lucide_ext}</a>
        <button type="button" class="seo-btn is-soft" data-copy-text="{esc(md_brief)}">{lucide_copy}<span>Copy Markdown</span></button>
      </div>
    </section>
    <div class="seo-kpis">
      <div class="seo-kpi"><div class="seo-kpi-v">{len(arts)}</div><div class="seo-kpi-k">Curated Stories</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{expl_cnt}</div><div class="seo-kpi-k">Visual Explainers</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{esc(info["latest_date"] or "—")}</div><div class="seo-kpi-k">Latest Curated</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{esc(pcat.title())}</div><div class="seo-kpi-k">Primary Beat</div></div>
    </div>
    {f'<section class="seo-card"><h2>Topics Covered by {esc(label)}</h2><div style="display:flex;flex-wrap:wrap;gap:4px">{topic_chips}</div></section>' if topic_chips else ''}
    <section class="seo-card">
      <h2>Curated Archive ({len(arts)} Stories)</h2>
      <div class="seo-list">{"".join(_row(a) for a in arts[:80])}</div>
    </section>
    {f'<section class="seo-card"><h2>Related {esc(pcat.title())} Publications</h2><div style="display:flex;flex-wrap:wrap;gap:4px">{rel_chips}</div></section>' if rel_chips else ''}
    {_follow_strip_html()}
    <section class="seo-card"><h2>Quick Answers</h2><dl class="seo-qa">{"".join(f"<dt>{esc(q)}</dt><dd>{esc(a)}</dd>" for q, a in qa)}</dl></section>
    """
    return 200, "text/html; charset=utf-8", render_shell(
        f"{label} ({dom}) — {len(arts)} Curated ML Papers, Explainers & RSS | {SITE_NAME}",
        f"Browse {len(arts)} curated ML papers, essays, and visual explainers from {label} ({dom}) on ML News, with a dedicated RSS feed.",
        f"/source/{dom}",
        body,
        active_nav="sources",
        jsonld_blocks=[col_ld, _faq_jsonld(qa)],
    )


def _follow_strip_html() -> str:
    lucide_rss = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 11a9 9 0 0 1 9 9"/><path d="M4 4a16 16 0 0 1 16 16"/><circle cx="5" cy="19" r="1"/></svg>'
    lucide_layers = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/><path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65"/><path d="m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"/></svg>'
    lucide_code = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>'
    return (
        '<section class="seo-card" style="display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap">'
        '<div><h2 style="margin:0 0 4px;display:flex;align-items:center;gap:7px">' + lucide_rss + '<span>Follow ML News Daily</span></h2>'
        '<p style="margin:0;font-size:13.5px;color:var(--muted)">Get daily arXiv papers with ground-up concept explainers, broad-ML opinions &amp; podcasts in Feedly, Inoreader, or JSON Feed.</p></div>'
        '<div class="seo-cta-row">'
        f'<a class="seo-btn" href="/subscribe">{lucide_rss}<span>Follow &amp; Feeds</span></a>'
        f'<a class="seo-btn is-soft" href="/network.opml">{lucide_layers}<span>4-Site OPML</span></a>'
        f'<a class="seo-btn is-soft" href="/feed.json">{lucide_code}<span>JSON Feed</span></a>'
        '</div></section>'
    )


def render_json_feed() -> tuple[int, str, str]:
    arts = fetch_arc_articles()[:40]
    items = []
    for a in arts:
        u = str(a.get("url") or "").strip()
        aid = str(a.get("id") or u)
        ts = int(a.get("time") or 0)
        pub = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if ts else None
        expl = _explainer_of(a)
        summ = f"{str(a.get('category') or 'ML').title()} · {str(a.get('source') or '')}"
        if expl.startswith("https://smalldocs.org/p/"):
            summ += f" · Visual Explainer: {expl}"
        entry: dict[str, Any] = {
            "id": f"{SITE_URL}/item?id={aid}" if a.get("id") else u,
            "url": f"{SITE_URL}/item?id={a['id']}" if a.get("id") else u,
            "external_url": with_ref(u) if u else None,
            "title": str(a.get("title") or "").strip(),
            "summary": summ,
            "tags": [str(t) for t in (a.get("tags") or []) if t],
        }
        if pub:
            entry["date_published"] = pub
        if not entry["external_url"]:
            entry.pop("external_url", None)
        items.append(entry)
    payload = {
        "version": "https://jsonfeed.org/version/1.1",
        "title": f"{SITE_NAME} — Papers, Visual Explainers & Frontier Evals",
        "home_page_url": f"{SITE_URL}/",
        "feed_url": f"{SITE_URL}/feed.json",
        "description": "Curated ML papers with ground-up SmallDocs concept explainers, broad-ML researcher essays, podcasts, and live frontier evals.",
        "icon": f"{SITE_URL}/og/default.png",
        "language": "en",
        "items": items,
    }
    return 200, "application/feed+json; charset=utf-8", json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def render_network_opml() -> tuple[int, str, str]:
    now_rfc = email.utils.formatdate(usegmt=True)
    body = f"""<?xml version="1.0" encoding="UTF-8"?>
<opml version="2.0">
  <head>
    <title>news.fyi Network — ML News, Trader News, Venture News &amp; F1 News</title>
    <dateCreated>{esc(now_rfc)}</dateCreated>
  </head>
  <body>
    <outline text="news.fyi Network" title="news.fyi Network">
      <outline type="rss" text="ML News — All Stories &amp; Paper Explainers" title="ML News — All Stories &amp; Paper Explainers" xmlUrl="https://mlnews.fyi/rss" htmlUrl="https://mlnews.fyi/"/>
      <outline type="rss" text="ML News — Research Papers" title="ML News — Research Papers" xmlUrl="https://mlnews.fyi/rss/paper" htmlUrl="https://mlnews.fyi/?tab=paper"/>
      <outline type="rss" text="ML News — Podcasts" title="ML News — Podcasts" xmlUrl="https://mlnews.fyi/rss/podcasts" htmlUrl="https://mlnews.fyi/podcasts"/>
      <outline type="rss" text="Venture News — All Stories" title="Venture News — All Stories" xmlUrl="https://venturenews.fyi/rss" htmlUrl="https://venturenews.fyi/"/>
      <outline type="rss" text="Venture News — Funding Rounds" title="Venture News — Funding Rounds" xmlUrl="https://venturenews.fyi/rss/funding" htmlUrl="https://venturenews.fyi/today"/>
      <outline type="rss" text="Trader News — All Stories" title="Trader News — All Stories" xmlUrl="https://tradernews.fyi/rss" htmlUrl="https://tradernews.fyi/"/>
      <outline type="rss" text="Trader News — Macro" title="Trader News — Macro" xmlUrl="https://tradernews.fyi/rss/macro" htmlUrl="https://tradernews.fyi/?tab=macro"/>
      <outline type="rss" text="F1 News — All Stories &amp; Pit Wall" title="F1 News — All Stories &amp; Pit Wall" xmlUrl="https://f1news.fyi/rss" htmlUrl="https://f1news.fyi/"/>
    </outline>
  </body>
</opml>
"""
    return 200, "text/x-opml; charset=utf-8", body


def render_subscribe_hub(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    rss_all = f"{SITE_URL}/rss"
    lucide_rss = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 11a9 9 0 0 1 9 9"/><path d="M4 4a16 16 0 0 1 16 16"/><circle cx="5" cy="19" r="1"/></svg>'
    lucide_copy = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>'
    lucide_layers = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/><path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65"/><path d="m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"/></svg>'
    lucide_code = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>'
    feeds = [
        ("All Curated ML Stories", "/rss", "Every arXiv paper + ground-up concept explainer, broad-ML essay, release & podcast."),
        ("Research Papers + Visual Explainers", "/rss/paper", "Newly published papers with inline public SmallDocs concept explainer URLs."),
        ("Broad-ML Opinions & Critiques", "/rss/opinion", "Researcher essays spanning robotics, RL, vision, theory, safety & LLMs."),
        ("Systems & Inference Engineering", "/rss/systems", "Kernels, serving engines, distributed training & hardware deep dives."),
        ("ML & AI Podcasts", "/rss/podcasts", "Curated researcher interviews with verified Spotify & Apple Podcasts deep links."),
    ]
    feed_rows = "".join(
        f'<div class="seo-row-card" style="align-items:center;flex-wrap:wrap">'
        f'<div><div class="seo-row-title">{esc(lbl)}</div><div class="seo-row-meta">{esc(desc)}</div></div>'
        f'<div class="seo-share-bar" style="margin:0">'
        f'<button type="button" class="seo-share-btn" data-copy-text="{esc(SITE_URL + path)}">{lucide_copy}<span>Copy URL</span></button>'
        f'<a class="seo-share-btn" href="{esc(path)}">{lucide_rss}<span>XML</span></a>'
        f'</div></div>'
        for lbl, path, desc in feeds
    )
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / Subscribe &amp; Feeds</div>
    <section class="seo-hero">
      <div style="margin-bottom:8px"><span class="seo-pill is-open">Zero Spam · Zero Tracking</span></div>
      <h1>Follow ML News — RSS, JSON Feed &amp; Network OPML</h1>
      <p class="seo-lead">Follow daily arXiv papers with ground-up concept explainers, broad-ML researcher essays, and frontier eval changes in Feedly, Inoreader, NetNewsWire, Slack/Discord bots, or import our full 4-site OPML bundle.</p>
      <div class="seo-cta-row">
        <button type="button" class="seo-btn" data-copy-text="{esc(rss_all)}">{lucide_copy}<span>Copy Main RSS URL</span></button>
        <a class="seo-btn is-soft" href="https://feedly.com/i/subscription/feed/{quote(rss_all, safe='')}" target="_blank" rel="noopener" data-no-ref="1">Open in Feedly</a>
        <a class="seo-btn is-soft" href="https://www.inoreader.com/?add_feed={quote(rss_all, safe='')}" target="_blank" rel="noopener" data-no-ref="1">Open in Inoreader</a>
        <a class="seo-btn is-soft" href="/feed.json">{lucide_code}<span>JSON Feed 1.1</span></a>
        <a class="seo-btn is-soft" href="/network.opml" download="news-fyi-network.opml">{lucide_layers}<span>4-Site OPML</span></a>
      </div>
    </section>
    <section class="seo-card">
      <h2>Dedicated ML Desk Feeds</h2>
      <div class="seo-list">{feed_rows}</div>
    </section>
    <section class="seo-card">
      <h2>Machine-Readable &amp; AI Agent Endpoints</h2>
      <div class="seo-list">
        <div class="seo-row-card" style="align-items:center;flex-wrap:wrap">
          <div><div class="seo-row-title">JSON Feed 1.1 (<code>/feed.json</code>)</div><div class="seo-row-meta">Structured JSON feed of the latest 40 curated ML stories with embedded SmallDocs explainer URLs.</div></div>
          <a class="seo-share-btn" href="/feed.json">{lucide_code}<span>Open /feed.json</span></a>
        </div>
        <div class="seo-row-card" style="align-items:center;flex-wrap:wrap">
          <div><div class="seo-row-title">LLMs &amp; AI Context Index (<code>/llms.txt</code> &amp; <code>/llms-full.txt</code>)</div><div class="seo-row-meta">Live frontier benchmark standings, OpenRouter traffic share, pricing &amp; visual explainers in Markdown.</div></div>
          <a class="seo-share-btn" href="/llms.txt">Open /llms.txt</a>
        </div>
        <div class="seo-row-card" style="align-items:center;flex-wrap:wrap">
          <div><div class="seo-row-title">4-Site Network OPML Bundle (<code>/network.opml</code>)</div><div class="seo-row-meta">Subscribe to ML News, Venture News, Trader News, and F1 News together in one click.</div></div>
          <a class="seo-share-btn" href="/network.opml" download="news-fyi-network.opml">{lucide_layers}<span>Download OPML</span></a>
        </div>
      </div>
    </section>
    """
    return 200, "text/html; charset=utf-8", render_shell(
        f"Subscribe & Feeds (RSS, JSON Feed & OPML) | {SITE_NAME}",
        "Follow ML News daily papers, ground-up SmallDocs concept explainers & frontier evals via RSS 2.0, JSON Feed 1.1, per-topic feeds, or the 4-site OPML bundle.",
        "/subscribe",
        body,
        active_nav="rss",
        og_image_path="/og/default.png",
    )


def render_year_review_2026(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    evals_data = ml_mod.query_all_evals(conn, range_key="1y")
    evals = evals_data.get("evals") or []
    traffic = ml_mod.query_traffic(conn, range_key="1y")
    labs_traffic = (traffic.get("labs") or [])[:10]
    summary = traffic.get("summary") or {}
    model_cnt = int(conn.execute("SELECT COUNT(DISTINCT model_slug) FROM eval_entries").fetchone()[0] or 0)
    expl_arts = _public_explainer_articles()
    all_arts = fetch_arc_articles()

    # Count #1 overall and #1 open-weights wins across all 20 benchmarks
    lab_wins: Counter[str] = Counter()
    open_wins: Counter[str] = Counter()
    eval_rows = []
    for ev in evals:
        ld = ev.get("leader") or {}
        op = ev.get("openLeader") or {}
        if ld.get("provider"):
            lab_wins[ld["provider"]] += 1
        if op.get("provider"):
            open_wins[op["provider"]] += 1
        op_cell = (
            f'<a href="/model/{esc(op.get("modelSlug", ""))}">{esc(op.get("modelName", ""))}</a> ({esc(op.get("scoreDisplay", ""))})'
            if op.get("modelName")
            else "—"
        )
        eval_rows.append(
            f'<tr><td><a href="/eval/{esc(ev["slug"])}"><strong>{esc(ev["shortName"])}</strong></a>'
            f' <span style="color:#726d62;font-size:12px">· {esc(ev.get("category") or "")}</span></td>'
            f'<td><a href="/model/{esc(ld.get("modelSlug", ""))}"><strong>{esc(ld.get("modelName", "—"))}</strong></a>'
            f' <span style="color:#726d62;font-size:12px">({esc(ld.get("provider", ""))})</span> · {esc(ld.get("scoreDisplay", ""))}</td>'
            f'<td>{op_cell}</td></tr>'
        )

    top_lab_name, top_lab_wins = lab_wins.most_common(1)[0] if lab_wins else ("Frontier", 0)
    max_wins = max(lab_wins.values()) if lab_wins else 1
    lab_bars = "".join(
        f'<div style="margin-bottom:10px">'
        f'<div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:4px">'
        f'<a href="/lab/{esc(slugify(lab))}" style="font-weight:600;color:#171614">{esc(lab)}</a>'
        f'<span style="color:#68645a">{cnt} #1 eval{"" if cnt == 1 else "s"}</span></div>'
        f'<div style="height:7px;background:#eceae4;border-radius:999px;overflow:hidden"><div style="width:{max(8, int(cnt / max_wins * 100))}%;height:100%;background:#6d28d9;border-radius:999px"></div></div>'
        f'</div>'
        for lab, cnt in lab_wins.most_common(8)
    )

    traffic_rows = "".join(
        f'<tr><td><a href="/lab/{esc(slugify(l.get("provider", "")))}"><strong>{esc(l.get("provider", ""))}</strong></a></td>'
        f'<td style="text-align:right;font-weight:700">{esc(l.get("shareDisplay", "—"))}</td>'
        f'<td style="text-align:right;color:#68645a">{esc(l.get("tokensDisplay", "—"))}</td></tr>'
        for l in labs_traffic[:8]
    )

    def _row(a: dict[str, Any]) -> str:
        t = str(a.get("title") or "").strip()
        u = str(a.get("url") or "").strip()
        src = str(a.get("source") or "").strip()
        cat = str(a.get("category") or "ml").strip()
        expl = _explainer_of(a)
        discuss = f'<a href="/item?id={a["id"]}">Discuss</a>' if a.get("id") else ""
        expl_btn = (
            f'<a class="seo-sdoc-btn" href="{esc(with_ref(expl))}" target="_blank" rel="noopener">Visual Explainer ↗</a>'
            if expl.startswith("https://smalldocs.org/p/")
            else ""
        )
        return (
            '<div class="seo-row-card"><div>'
            f'<div class="seo-row-title"><a href="{esc(with_ref(u))}" target="_blank" rel="nofollow ugc noopener">{esc(t)}</a></div>'
            f'<div class="seo-row-meta"><span class="seo-pill">{esc(cat)}</span><span>{esc(src)}</span>{discuss}</div>'
            f'</div>{expl_btn}</div>'
        )

    opinions = [a for a in all_arts if a.get("category") in ("opinion", "podcast", "systems")]
    opinions.sort(key=lambda x: (int(x.get("score") or 0), int(x.get("time") or 0)), reverse=True)

    md_lines = [
        f"# 2026 in Machine Learning & AI — {SITE_NAME}",
        f"- {len(evals)} live Epoch AI frontier benchmarks · {model_cnt} tracked models · {len(expl_arts)} ground-up SmallDocs paper explainers",
        f"- #1 Overall Lab by Benchmark Wins: {top_lab_name} ({top_lab_wins}/{len(evals)} evals)",
        "",
        "## Frontier Benchmark Leaders Entering 2027",
    ] + [
        f"- {ev['shortName']}: {(ev.get('leader') or {}).get('modelName', 'N/A')} ({(ev.get('leader') or {}).get('scoreDisplay', '')}) | Open #1: {(ev.get('openLeader') or {}).get('modelName', '—')}"
        for ev in evals[:8]
    ] + [f"\nFull live 2026 ML report: {SITE_URL}/2026"]
    tweet_txt = f"2026 in Machine Learning & AI: {len(evals)} frontier benchmarks, {model_cnt} models & {len(expl_arts)} ground-up paper concept explainers. #1 eval lab: {top_lab_name} ({top_lab_wins} #1s)."
    share = render_share_bar(f"{SITE_URL}/2026", tweet_txt, "\n".join(md_lines))

    qa = [
        (
            "Which AI lab led frontier benchmarks at the end of 2026?",
            f"Across {len(evals)} live Epoch AI benchmarks tracked on ML News, {top_lab_name} holds the most #1 overall positions ({top_lab_wins} benchmarks).",
        ),
        (
            "How many visual ML paper explainers are in the ML News 2026 library?",
            f"ML News hosts {len(expl_arts)} free, public ground-up SmallDocs concept explainers covering world models, robotics, agents, interpretability, inference, and ML theory.",
        ),
        (
            "Where can I compare frontier AI models head-to-head and check live API pricing?",
            f"Compare any two frontier models on {SITE_URL}/compare, browse all {len(evals)} evals at {SITE_URL}/evals, or inspect live OpenRouter token pricing at {SITE_URL}/pricing.",
        ),
    ]
    news_ld = '<script type="application/ld+json">' + json.dumps({
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": f"2026 in Machine Learning & AI — {len(evals)} Benchmarks, Frontier Models & {len(expl_arts)} Visual Paper Explainers",
        "datePublished": "2026-12-25T10:00:00Z",
        "dateModified": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mainEntityOfPage": f"{SITE_URL}/2026",
        "image": [f"{SITE_URL}/og/2026.png"],
        "publisher": {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL},
    }).replace("</", "<\\/") + "</script>"
    item_ld = '<script type="application/ld+json">' + json.dumps({
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": "2026 Frontier AI Benchmarks",
        "numberOfItems": len(evals),
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": ev["shortName"], "url": f"{SITE_URL}/eval/{ev['slug']}"}
            for i, ev in enumerate(evals)
        ],
    }).replace("</", "<\\/") + "</script>"
    faq_items = "".join(f"<dt><strong>{esc(q)}</strong></dt><dd style='margin:4px 0 12px;color:#555'>{esc(a)}</dd>" for q, a in qa)
    body = f"""
    <div class="seo-crumbs"><a href="/">ML News</a> / 2026 Year in Review</div>
    <section class="seo-hero">
      <div style="margin-bottom:8px"><span class="seo-pill is-open">2026 Year in Review</span> <span class="seo-pill">Live Frontier Data</span></div>
      <h1>2026 in Machine Learning &amp; AI — Year in Review</h1>
      <p class="seo-lead">The live end-of-year snapshot of AI progress: all {len(evals)} frontier Epoch AI benchmarks, closed vs. open-weights leaders, OpenRouter real-world token market share, ground-up paper concept explainers, and top broad-ML essays.</p>
      <div class="seo-cta-row">
        <a class="seo-btn" href="/evals">Explore All {len(evals)} Benchmarks →</a>
        <a class="seo-btn is-soft" href="/compare">Head-to-Head Compare</a>
        <a class="seo-btn is-soft" href="/explainers">All {len(expl_arts)} Paper Explainers</a>
      </div>
      {share}
    </section>
    <div class="seo-kpis">
      <div class="seo-kpi"><div class="seo-kpi-v">{len(evals)}</div><div class="seo-kpi-k">Frontier Benchmarks</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{model_cnt}</div><div class="seo-kpi-k">Evaluated Models</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v">{len(expl_arts)}</div><div class="seo-kpi-k">Concept Explainers</div></div>
      <div class="seo-kpi"><div class="seo-kpi-v" style="font-size:17px">{esc(top_lab_name)} ({top_lab_wins})</div><div class="seo-kpi-k">Most #1 Evals</div></div>
    </div>
    <section class="seo-card">
      <h2>All {len(evals)} Frontier Benchmarks — Overall vs. Open-Weights Leaders</h2>
      <div style="overflow-x:auto"><table class="seo-table"><thead><tr><th>Benchmark</th><th>#1 Overall</th><th>#1 Open Weights</th></tr></thead><tbody>{''.join(eval_rows)}</tbody></table></div>
    </section>
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px">
      <section class="seo-card">
        <h2>Frontier Labs by #1 Eval Wins</h2>
        {lab_bars}
        <p style="margin:10px 0 0;font-size:12.5px;color:#68645a">Browse all labs &amp; model lineups on <a href="/labs">/labs</a> or <a href="/open-weights">/open-weights</a>.</p>
      </section>
      <section class="seo-card">
        <h2>OpenRouter Real-World Token Share ({esc(summary.get("totalTokensDisplay", "Weekly"))})</h2>
        <div style="overflow-x:auto"><table class="seo-table"><thead><tr><th>Lab</th><th style="text-align:right">Share</th><th style="text-align:right">Volume</th></tr></thead><tbody>{traffic_rows}</tbody></table></div>
        <p style="margin:10px 0 0;font-size:12.5px;color:#68645a">Full traffic &amp; API cost breakdown on <a href="/traffic">/traffic</a> and <a href="/pricing">/pricing</a>.</p>
      </section>
    </div>
    <section class="seo-card">
      <h2>Standout 2026 ML Papers with Visual Concept Explainers</h2>
      <div class="seo-list">{''.join(_row(a) for a in expl_arts[:12]) or '<p>Browse all decks at <a href="/explainers">/explainers</a>.</p>'}</div>
    </section>
    <section class="seo-card">
      <h2>Top Broad-ML Opinions, Systems Deep Dives &amp; Podcasts of 2026</h2>
      <div class="seo-list">{''.join(_row(a) for a in opinions[:10]) or '<p>Explore the live feed on <a href="/">ML News</a>.</p>'}</div>
    </section>
    <section class="seo-card">
      <h2>Quick Answers</h2>
      <dl style="margin:0">{faq_items}</dl>
    </section>
    """
    return 200, "text/html; charset=utf-8", render_shell(
        f"2026 in Machine Learning & AI — {len(evals)} Benchmarks, Frontier Models & Visual Paper Explainers | ML News",
        f"2026 AI & ML year in review: all {len(evals)} Epoch AI benchmark leaders, closed vs open-weights gap, OpenRouter market share, and {len(expl_arts)} ground-up paper concept explainers.",
        "/2026",
        body,
        active_nav="2026",
        jsonld_blocks=[news_ld, item_ld, _faq_jsonld(qa)],
        og_image_path="/og/2026.png",
    )


ML_NATIVE_CSS = """
:root{--bg:#f7f6f2;--surface:#ffffff;--soft:#f2f0e8;--ink:#141418;--muted:#68645a;--border:#e4e1da;--accent:#6d28d9;--mono:ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace;}
html[data-theme="dark"]{--bg:#111317;--surface:#181b22;--soft:#20242e;--ink:#eef1f6;--muted:#9aa3b2;--border:#282e3b;--accent:#a78bfa;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 system-ui,-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;-webkit-font-smoothing:antialiased}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
.ml-topbar{position:sticky;top:0;z-index:40;background:rgba(255,255,255,.94);backdrop-filter:blur(10px);border-bottom:1px solid var(--border)}
html[data-theme="dark"] .ml-topbar{background:rgba(20,23,29,.94)}
.ml-topbar-in{max-width:1180px;margin:0 auto;padding:8px 18px;display:flex;align-items:center;justify-content:space-between;gap:12px;overflow-x:auto;scrollbar-width:none}
.ml-topbar-in::-webkit-scrollbar{display:none}
.ml-top-l,.ml-top-r{display:flex;align-items:center;gap:8px;flex-shrink:0}
.ml-brand{display:inline-flex;align-items:center;gap:8px;font-weight:750;font-size:15.5px;color:var(--ink);letter-spacing:-.02em;text-decoration:none!important}
.ml-theme-btn{width:32px;height:32px;border-radius:8px;border:1px solid var(--border);background:var(--surface);color:var(--ink);display:inline-flex;align-items:center;justify-content:center;cursor:pointer}
.ml-nav{display:inline-flex;align-items:center;gap:4px}
.ml-nav a{display:inline-flex;align-items:center;gap:6px;height:32px;padding:0 10px;border-radius:8px;font-size:13.5px;font-weight:600;color:var(--muted);text-decoration:none!important;white-space:nowrap}
.ml-nav a:hover{background:var(--soft);color:var(--ink)}
.ml-nav a.is-submit{border:1px solid var(--border);background:var(--surface);color:var(--ink)}
.ml-sister{display:inline-flex;align-items:center;gap:4px;height:30px;padding:0 10px;border-radius:8px;font-size:12.5px;font-weight:650;text-decoration:none!important;white-space:nowrap}
.ml-sister.is-tn{background:#e9f5ed;color:#236336;border:1px solid #cce6d5}
.ml-sister.is-vn{background:#eef1fd;color:#3644a8;border:1px solid #d7defa}
.ml-sister.is-f1{background:#fef2f2;color:#b91c1c;border:1px solid #fecaca}
html[data-theme="dark"] .ml-sister.is-tn{background:rgba(34,197,94,.14);color:#86efac;border-color:rgba(34,197,94,.3)}
html[data-theme="dark"] .ml-sister.is-vn{background:rgba(99,102,241,.16);color:#a5b4fc;border-color:rgba(99,102,241,.34)}
html[data-theme="dark"] .ml-sister.is-f1{background:rgba(239,68,68,.16);color:#fca5a5;border-color:rgba(239,68,68,.34)}
.ml-login-btn{display:inline-flex;align-items:center;height:30px;padding:0 12px;border-radius:8px;background:#2f4799;color:#fff!important;font-size:12.5px;font-weight:650;text-decoration:none!important}
.ml-wrap{max-width:980px;margin:0 auto;padding:18px 18px 48px}
.ml-crumb{display:flex;align-items:center;gap:7px;font-size:12.5px;color:var(--muted);margin-bottom:10px}
.ml-crumb a{color:var(--muted)}
.ml-page-head{display:flex;align-items:flex-end;justify-content:space-between;gap:14px;flex-wrap:wrap;margin-bottom:18px}
.ml-page-head h1{margin:0;font-size:24px;line-height:1.22;letter-spacing:-.02em;color:var(--ink)}
.ml-page-sub{margin-top:5px;font-size:14px;color:var(--muted)}
.ml-head-nav{display:inline-flex;align-items:center;gap:6px;flex-wrap:wrap}
.ml-pill-link{display:inline-flex;align-items:center;gap:5px;height:30px;padding:0 11px;border-radius:8px;border:1px solid var(--border);background:var(--surface);color:var(--ink);font-size:13px;font-weight:600;text-decoration:none!important}
.ml-pill-link.is-active{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.ml-panel{background:var(--surface);border:1px solid var(--border);border-radius:12px;overflow:hidden;margin-bottom:18px}
.ml-panel-head{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;padding:12px 15px;border-bottom:1px solid var(--border);background:var(--soft)}
.ml-panel-title{font-size:14.5px;font-weight:700;color:var(--ink)}
.ml-seg{display:inline-flex;gap:3px;padding:2px;border-radius:8px;background:var(--surface);border:1px solid var(--border)}
.ml-seg-btn{border:0;background:transparent;color:var(--muted);font:600 12.5px/1 inherit;padding:6px 10px;border-radius:6px;cursor:pointer}
.ml-seg-btn.is-active{background:var(--ink);color:var(--bg)}
.ml-story{padding:14px 16px;border-bottom:1px solid var(--border)}
.ml-story:last-child{border-bottom:0}
.ml-story-hl{font-size:17px;font-weight:500;line-height:1.34;letter-spacing:-.01em;margin:0 0 6px}
.ml-story-hl a{color:var(--ink)}
.ml-story-hl a:hover{color:var(--accent);text-decoration:none}
.ml-story-meta{display:flex;align-items:center;flex-wrap:wrap;gap:6px 10px;font-size:12.5px;color:var(--muted)}
.ml-story-meta a{color:var(--muted)}
.ml-story-meta a:hover{color:var(--ink)}
.ml-cat{display:inline-flex;align-items:center;height:22px;padding:0 7px;border-radius:5px;font-size:10.5px;font-weight:700;text-transform:uppercase;letter-spacing:.04em}
.ml-cat.is-paper{background:#f3e8ff;color:#6d28d9;border:1px solid #ddd6fe}
.ml-cat.is-opinion{background:#fff7ed;color:#c2410c;border:1px solid #fed7aa}
.ml-cat.is-systems{background:#ecfdf5;color:#047857;border:1px solid #a7f3d0}
.ml-cat.is-education{background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe}
.ml-cat.is-podcast{background:#fdf2f8;color:#be185d;border:1px solid #fbcfe8}
.ml-cat.is-release,.ml-cat.is-eval{background:#fefce8;color:#a16207;border:1px solid #fde68a}
.ml-sdoc{display:inline-flex;align-items:center;gap:4px;height:22px;padding:0 8px;border-radius:5px;background:#eff6ff;color:#1d4ed8!important;border:1px solid #bfdbfe;font-size:12px;font-weight:600;text-decoration:none!important}
.ml-sdoc:hover{background:#dbeafe}
.ml-tbl{width:100%;border-collapse:collapse;font-size:13.5px}
.ml-tbl th{text-align:left;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);padding:9px 14px;border-bottom:1px solid var(--border)}
.ml-tbl td{padding:10px 14px;border-bottom:1px solid var(--border)}
.ml-tbl tr:last-child td{border-bottom:0}
.ml-foot{max-width:980px;margin:0 auto;padding:18px;border-top:1px solid var(--border);display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px;font-size:12.5px;color:var(--muted)}
.ml-foot a{color:var(--muted)}
@media(max-width:640px){.ml-story-hl{font-size:15.25px}.ml-page-head h1{font-size:20px}}
"""


def render_ml_native_shell(
    title: str,
    description: str,
    canonical_path: str,
    body_html: str,
    og_image_path: str = "/og/default.png",
) -> str:
    canon = f"{SITE_URL}{canonical_path}"
    og_img = f"{SITE_URL}{og_image_path}"
    ico_ext = '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg>'
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{esc(canon)}">
<link rel="alternate" type="application/rss+xml" title="ML News RSS" href="{esc(SITE_URL)}/rss">
<link rel="icon" type="image/svg+xml" href="/ml-logo.svg?v=2">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:type" content="website">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(canon)}">
<meta property="og:image" content="{esc(og_img)}?v=2">
<meta name="twitter:card" content="summary_large_image">
<script>try{{if(localStorage.getItem('ml-news.theme.v1')==='dark')document.documentElement.setAttribute('data-theme','dark');}}catch(_){{}}</script>
<style>{ML_NATIVE_CSS}</style>
<script defer src="/pulse.js"></script>
</head>
<body>
<header class="ml-topbar">
  <div class="ml-topbar-in">
    <div class="ml-top-l">
      <a class="ml-brand" href="/">{ML_LOGO_SVG}<span>ML News</span></a>
      <button id="ml-theme-toggle" class="ml-theme-btn" type="button" aria-label="Toggle dark mode"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg></button>
      <nav class="ml-nav" aria-label="Primary navigation">
        <a href="/"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg><span>Home</span></a>
        <a href="/chat"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/></svg><span>Chat</span></a>
        <a href="/submit" class="is-submit"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="M12 5v14"/></svg><span>Submit</span></a>
      </nav>
    </div>
    <div class="ml-top-r">
      <a class="ml-sister is-tn" href="https://tradernews.fyi" target="_blank" rel="noopener"><span>Trader News</span>{ico_ext}</a>
      <a class="ml-sister is-vn" href="https://venturenews.fyi" target="_blank" rel="noopener"><span>Venture News</span>{ico_ext}</a>
      <a class="ml-sister is-f1" href="https://f1news.fyi" target="_blank" rel="noopener"><span>F1 News</span>{ico_ext}</a>
      <a class="ml-login-btn" href="/login">Sign in</a>
    </div>
  </div>
</header>
<main class="ml-wrap">
{body_html}
</main>
<footer class="ml-foot">
  <span><a href="/">ML News</a> · Operated by Odd Solutions Ltd · <a href="mailto:hi@allthenews.fyi">hi@allthenews.fyi</a></span>
  <span style="display:flex;gap:12px;flex-wrap:wrap"><a href="/today">Today</a><a href="/this-week">This Week</a><a href="/explainers">Explainers</a><a href="/evals">Evals</a><a href="/archive">Archive</a><a href="/rss">RSS</a><a href="https://allthenews.fyi/terms">Terms</a><a href="https://allthenews.fyi/privacy">Privacy</a><a href="https://allthenews.fyi/terms#copyright">Copyright</a></span>
</footer>
<script>(function(){{var b=document.getElementById('ml-theme-toggle');if(!b)return;var sun='<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/></svg>';var moon='<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg>';var sync=function(){{b.innerHTML=document.documentElement.getAttribute('data-theme')==='dark'?sun:moon;}};sync();b.addEventListener('click',function(){{var d=document.documentElement.getAttribute('data-theme')==='dark';if(d){{document.documentElement.removeAttribute('data-theme');try{{localStorage.setItem('ml-news.theme.v1','light');}}catch(_){{}}}}else{{document.documentElement.setAttribute('data-theme','dark');try{{localStorage.setItem('ml-news.theme.v1','dark');}}catch(_){{}}}}sync();}});}})();</script>
</body>
</html>"""


def render_year_hub_2027(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    arts = fetch_arc_articles()
    arts_2027 = [a for a in arts if datetime.datetime.fromtimestamp(int(a.get("time") or 0), tz=datetime.timezone.utc).year >= 2027] or arts[:30]
    arts_2027.sort(key=lambda x: int(x.get("time") or 0), reverse=True)
    evals_data = ml_mod.query_all_evals(conn, range_key="1y")
    evals = evals_data.get("evals") or []
    traffic = ml_mod.query_traffic(conn, range_key="1y")
    top_labs = (traffic.get("labs") or [])[:5]
    explainers = [a for a in arts_2027 if _explainer_of(a).startswith("https://smalldocs.org/p/")]
    ico_sdoc = '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="3"/><path d="M7 8h10M7 12h8M7 16h5"/></svg>'
    ico_ext = '<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg>'

    story_rows = []
    for a in arts_2027[:30]:
        t = str(a.get("title") or "").strip()
        u = str(a.get("url") or "").strip()
        cat = str(a.get("category") or "paper").strip().lower()
        dom = ""
        try:
            dom = (urlsplit(u).hostname or "").lower().removeprefix("www.")
        except Exception:
            dom = ""
        expl = _explainer_of(a)
        comm = f'<a href="/item?id={a["id"]}">Comments</a>' if a.get("id") else ""
        expl_btn = f'<a class="ml-sdoc" href="{esc(with_ref(expl))}" target="_blank" rel="noopener">{ico_sdoc}<span>SmallDocs explainer</span>{ico_ext}</a>' if expl.startswith("https://smalldocs.org/p/") else ""
        fav = f'<img src="https://www.google.com/s2/favicons?domain={quote(dom)}&sz=32" width="13" height="13" alt="" style="border-radius:3px" loading="lazy">' if dom else ""
        story_rows.append(
            f'<article class="ml-story" data-ml-cat="{esc(cat)}">'
            f'<h3 class="ml-story-hl"><a href="{esc(with_ref(u))}" target="_blank" rel="nofollow ugc noopener">{esc(t)}</a></h3>'
            f'<div class="ml-story-meta"><span class="ml-cat is-{esc(cat)}">{esc(cat)}</span><span style="display:inline-flex;align-items:center;gap:5px">{fav}{esc(dom or a.get("source") or "")}</span>{comm}{expl_btn}</div>'
            f'</article>'
        )

    eval_rows = []
    for ev in evals[:12]:
        ld = ev.get("leader") or {}
        op = ev.get("openLeader") or {}
        op_cell = f'<a href="/model/{esc(op.get("modelSlug", ""))}">{esc(op.get("modelName", ""))}</a> ({esc(op.get("scoreDisplay", ""))})' if op.get("modelName") else "-"
        eval_rows.append(
            f'<tr><td><a href="/eval/{esc(ev["slug"])}"><strong>{esc(ev["shortName"])}</strong></a></td>'
            f'<td><a href="/model/{esc(ld.get("modelSlug", ""))}">{esc(ld.get("modelName", "-"))}</a> <strong>({esc(ld.get("scoreDisplay", ""))})</strong></td>'
            f'<td>{op_cell}</td></tr>'
        )

    body = f"""
<nav class="ml-crumb"><a href="/">ML News</a><span>/</span><span>2027</span></nav>
<header class="ml-page-head">
  <div>
    <h1>2027 in Machine Learning &amp; AI</h1>
    <div class="ml-page-sub">{len(evals)} Epoch AI benchmarks · frontier &amp; open-weights rankings · {len(explainers)} SmallDocs explainers</div>
  </div>
  <div class="ml-head-nav">
    <a class="ml-pill-link" href="/today">Today</a>
    <a class="ml-pill-link" href="/this-week">7-Day</a>
    <a class="ml-pill-link is-active" href="/2027">2027</a>
    <a class="ml-pill-link" href="/2026">2026 Archive</a>
    <a class="ml-pill-link" href="/evals">Evals</a>
    <a class="ml-pill-link" href="/explainers">Explainers</a>
  </div>
</header>

<section class="ml-panel">
  <div class="ml-panel-head">
    <div class="ml-panel-title">Current Benchmark Leaders (2027)</div>
    <a class="ml-pill-link" href="/evals">All {len(evals)} benchmarks</a>
  </div>
  <div style="overflow-x:auto"><table class="ml-tbl"><thead><tr><th>Benchmark</th><th>#1 Overall</th><th>#1 Open Weights</th></tr></thead><tbody>{''.join(eval_rows)}</tbody></table></div>
  {f'<div style="padding:10px 14px;border-top:1px solid var(--border);font-size:12.5px;color:var(--muted)">Top OpenRouter traffic labs: ' + ', '.join(f'<a href="/lab/{slugify(l.get("provider", ""))}">{esc(l.get("provider", ""))}</a> ({esc(l.get("shareDisplay", ""))})' for l in top_labs) + '</div>' if top_labs else ''}
</section>

<section class="ml-panel" id="ml-2027-feed">
  <div class="ml-panel-head">
    <div class="ml-panel-title">2027 Papers, Opinions &amp; Systems ({len(story_rows)})</div>
    <div class="ml-seg">
      <button type="button" class="ml-seg-btn is-active" data-cat-btn="all">All</button>
      <button type="button" class="ml-seg-btn" data-cat-btn="paper">Papers</button>
      <button type="button" class="ml-seg-btn" data-cat-btn="opinion">Opinions</button>
      <button type="button" class="ml-seg-btn" data-cat-btn="systems">Systems</button>
      <button type="button" class="ml-seg-btn" data-cat-btn="education">Education</button>
    </div>
  </div>
  <div>{''.join(story_rows)}</div>
</section>

<script>(function(){{
  var box=document.getElementById('ml-2027-feed');
  if(!box) return;
  box.querySelectorAll('[data-cat-btn]').forEach(function(b){{
    b.addEventListener('click',function(){{
      var c=b.getAttribute('data-cat-btn')||'all';
      box.querySelectorAll('[data-cat-btn]').forEach(function(x){{ x.classList.toggle('is-active', x===b); }});
      box.querySelectorAll('[data-ml-cat]').forEach(function(el){{ el.style.display=(c==='all'||el.getAttribute('data-ml-cat')===c)?'':'none'; }});
    }});
  }});
}})();</script>"""
    return 200, "text/html; charset=utf-8", render_ml_native_shell(
        "2027 in Machine Learning & AI | ML News",
        f"2027 machine learning hub: frontier and open-weights rankings across {len(evals)} Epoch AI benchmarks, OpenRouter traffic, and curated papers with SmallDocs concept explainers.",
        "/2027",
        body,
        og_image_path="/og/2027.png",
    )


def render_this_week(conn: sqlite3.Connection, ml_mod: Any) -> tuple[int, str, str]:
    arts = fetch_arc_articles()
    cutoff = time.time() - 7 * 86400
    recent = [a for a in arts if int(a.get("time") or 0) >= cutoff] or arts[:40]
    recent.sort(key=lambda x: int(x.get("time") or 0), reverse=True)

    papers = [a for a in recent if a.get("category") == "paper" or "paper" in (a.get("tags") or [])]
    explainers = [a for a in recent if _explainer_of(a).startswith("https://smalldocs.org/p/")]
    opinions = [a for a in recent if a.get("category") == "opinion" or "opinion" in (a.get("tags") or [])]

    evals_data = ml_mod.query_all_evals(conn, range_key="1y")
    evals = evals_data.get("evals") or []
    traffic = ml_mod.query_traffic(conn, range_key="1y")
    top_labs = (traffic.get("labs") or [])[:5]
    today_dt = datetime.date.today()
    week_start = today_dt - datetime.timedelta(days=6)
    week_label = (
        f"{week_start.strftime('%b %d').replace(' 0', ' ')} - "
        f"{today_dt.strftime('%b %d, %Y').replace(' 0', ' ')}"
    )

    ico_sdoc = '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="3"/><path d="M7 8h10M7 12h8M7 16h5"/></svg>'
    ico_ext = '<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg>'

    def _story_row(a: dict[str, Any]) -> str:
        t = str(a.get("title") or "").strip()
        u = str(a.get("url") or "").strip()
        cat = str(a.get("category") or "paper").strip().lower()
        dom = ""
        try:
            dom = (urlsplit(u).hostname or "").lower().removeprefix("www.")
        except Exception:
            dom = ""
        expl = _explainer_of(a)
        comments_link = f'<a href="/item?id={a["id"]}">Comments</a>' if a.get("id") else ""
        expl_btn = (
            f'<a class="ml-sdoc" href="{esc(with_ref(expl))}" target="_blank" rel="noopener">{ico_sdoc}<span>SmallDocs explainer</span>{ico_ext}</a>'
            if expl.startswith("https://smalldocs.org/p/")
            else ""
        )
        fav = (
            f'<img src="https://www.google.com/s2/favicons?domain={quote(dom)}&sz=32" width="13" height="13" alt="" style="border-radius:3px" loading="lazy">'
            if dom else ""
        )
        return (
            f'<article class="ml-story" data-ml-cat="{esc(cat)}">'
            f'<h3 class="ml-story-hl"><a href="{esc(with_ref(u))}" target="_blank" rel="nofollow ugc noopener">{esc(t)}</a></h3>'
            f'<div class="ml-story-meta">'
            f'<span class="ml-cat is-{esc(cat)}">{esc(cat)}</span>'
            f'<span style="display:inline-flex;align-items:center;gap:5px">{fav}{esc(dom or a.get("source") or "")}</span>'
            f'{comments_link}'
            f'{expl_btn}'
            f'</div></article>'
        )

    eval_rows = []
    for ev in evals[:8]:
        ld = ev.get("leader") or {}
        op = ev.get("openLeader") or {}
        op_cell = (
            f'<a href="/model/{esc(op.get("modelSlug", ""))}">{esc(op.get("modelName", ""))}</a> ({esc(op.get("scoreDisplay", ""))})'
            if op.get("modelName") else "-"
        )
        eval_rows.append(
            f'<tr>'
            f'<td><a href="/eval/{esc(ev["slug"])}"><strong>{esc(ev["shortName"])}</strong></a></td>'
            f'<td><a href="/model/{esc(ld.get("modelSlug", ""))}">{esc(ld.get("modelName", "-"))}</a> <strong>({esc(ld.get("scoreDisplay", ""))})</strong></td>'
            f'<td>{op_cell}</td>'
            f'</tr>'
        )

    story_items = recent[:32]
    body = f"""
<nav class="ml-crumb"><a href="/">ML News</a><span>/</span><span>This Week</span></nav>
<header class="ml-page-head">
  <div>
    <h1>This Week in Machine Learning ({esc(week_label)})</h1>
    <div class="ml-page-sub"><strong>{len(recent)} stories</strong> · {len(explainers)} SmallDocs explainers · {len(papers)} papers · {len(opinions)} researcher opinions</div>
  </div>
  <div class="ml-head-nav">
    <a class="ml-pill-link" href="/today">Today</a>
    <a class="ml-pill-link is-active" href="/this-week">7-Day</a>
    <a class="ml-pill-link" href="/explainers">Explainers</a>
    <a class="ml-pill-link" href="/evals">Evals</a>
  </div>
</header>

<section class="ml-panel" id="ml-week-feed">
  <div class="ml-panel-head">
    <div class="ml-panel-title">Curated Stories This Week ({len(story_items)})</div>
    <div class="ml-seg">
      <button type="button" class="ml-seg-btn is-active" data-cat-btn="all">All</button>
      <button type="button" class="ml-seg-btn" data-cat-btn="paper">Papers</button>
      <button type="button" class="ml-seg-btn" data-cat-btn="opinion">Opinions</button>
      <button type="button" class="ml-seg-btn" data-cat-btn="systems">Systems</button>
      <button type="button" class="ml-seg-btn" data-cat-btn="education">Education</button>
    </div>
  </div>
  <div>{''.join(_story_row(a) for a in story_items) or '<p style="padding:16px;color:var(--muted)">No stories indexed in this window yet.</p>'}</div>
</section>

<section class="ml-panel">
  <div class="ml-panel-head">
    <div class="ml-panel-title">Frontier Benchmark Leaders</div>
    <a class="ml-pill-link" href="/evals">All {len(evals)} benchmarks</a>
  </div>
  <div style="overflow-x:auto"><table class="ml-tbl"><thead><tr><th>Benchmark</th><th>#1 Overall</th><th>#1 Open Weights</th></tr></thead><tbody>{''.join(eval_rows)}</tbody></table></div>
  {f'<div style="padding:10px 14px;border-top:1px solid var(--border);font-size:12.5px;color:var(--muted)">Top OpenRouter traffic labs: ' + ', '.join(f'<a href="/lab/{slugify(l.get("provider", ""))}">{esc(l.get("provider", ""))}</a> ({esc(l.get("shareDisplay", ""))})' for l in top_labs) + '</div>' if top_labs else ''}
</section>

<script>(function(){{
  var box=document.getElementById('ml-week-feed');
  if(!box) return;
  box.querySelectorAll('[data-cat-btn]').forEach(function(b){{
    b.addEventListener('click',function(){{
      var c=b.getAttribute('data-cat-btn')||'all';
      box.querySelectorAll('[data-cat-btn]').forEach(function(x){{ x.classList.toggle('is-active', x===b); }});
      box.querySelectorAll('[data-ml-cat]').forEach(function(el){{ el.style.display=(c==='all'||el.getAttribute('data-ml-cat')===c)?'':'none'; }});
    }});
  }});
}})();</script>"""
    return 200, "text/html; charset=utf-8", render_ml_native_shell(
        f"This Week in Machine Learning ({week_label}) | ML News",
        f"Weekly machine learning roundup ({week_label}): {len(explainers)} SmallDocs concept explainers, {len(papers)} papers, {len(opinions)} researcher opinions, and frontier eval leaders.",
        "/this-week",
        body,
        og_image_path="/og/this-week.png",
    )


def render_og_image(path: str, conn: sqlite3.Connection, ml_mod: Any) -> Optional[tuple[int, str, Union[str, bytes]]]:
    if og_cards is None or not og_cards.HAS_PIL:
        return None
    if path == "/og/default.png":
        evals_data = ml_mod.query_all_evals(conn, range_key="1y")
        evals = evals_data.get("evals") or []
        traffic = ml_mod.query_traffic(conn, range_key="1y")
        top_lab = ((traffic.get("labs") or [{}])[0]).get("provider", "")
        model_cnt = conn.execute("SELECT COUNT(DISTINCT model_slug) FROM eval_entries").fetchone()[0]
        expl_cnt = len(_public_explainer_articles())
        png = og_cards.render_default_card(len(evals), int(model_cnt or 0), expl_cnt, top_lab)
        return (200, "image/png", png) if png else None

    if path == "/og/today.png":
        arts = fetch_arc_articles()
        cutoff = time.time() - 36 * 3600
        recent = [a for a in arts if int(a.get("time") or 0) >= cutoff] or arts[:15]
        papers = [a for a in recent if a.get("category") == "paper" or "paper" in (a.get("tags") or [])]
        explainers = [a for a in recent if _explainer_of(a).startswith("https://smalldocs.org/p/")]
        opinions = [a for a in recent if a.get("category") == "opinion" or "opinion" in (a.get("tags") or [])]
        today_label = datetime.date.today().strftime("%b %d, %Y").replace(" 0", " ")
        evals = (ml_mod.query_all_evals(conn, range_key="1y").get("evals") or [])[:3]
        highlights = [f"{ev['shortName']}: #1 {(ev.get('leader') or {}).get('modelName', 'N/A')} ({(ev.get('leader') or {}).get('scoreDisplay', '')})" for ev in evals]
        png = og_cards.render_this_week_card(f"Today · {today_label}", len(papers), len(explainers), len(opinions), highlights)
        return (200, "image/png", png) if png else None

    if path == "/og/this-week.png":
        arts = fetch_arc_articles()
        cutoff = time.time() - 7 * 86400
        recent = [a for a in arts if int(a.get("time") or 0) >= cutoff] or arts[:40]
        papers = [a for a in recent if a.get("category") == "paper" or "paper" in (a.get("tags") or [])]
        explainers = [a for a in recent if _explainer_of(a).startswith("https://smalldocs.org/p/")]
        opinions = [a for a in recent if a.get("category") == "opinion" or "opinion" in (a.get("tags") or [])]
        today_dt = datetime.date.today()
        week_label = f"{(today_dt - datetime.timedelta(days=6)).strftime('%b %d').replace(' 0', ' ')}-{today_dt.strftime('%b %d').replace(' 0', ' ')}"
        evals = (ml_mod.query_all_evals(conn, range_key="1y").get("evals") or [])[:3]
        highlights = [f"{ev['shortName']}: #1 {(ev.get('leader') or {}).get('modelName', 'N/A')} ({(ev.get('leader') or {}).get('scoreDisplay', '')})" for ev in evals]
        png = og_cards.render_this_week_card(week_label, len(papers), len(explainers), len(opinions), highlights)
        return (200, "image/png", png) if png else None

    if path == "/og/2027.png":
        evals_data = ml_mod.query_all_evals(conn, range_key="1y")
        evals = evals_data.get("evals") or []
        model_cnt = conn.execute("SELECT COUNT(DISTINCT model_slug) FROM eval_entries").fetchone()[0]
        expl_cnt = len(_public_explainer_articles())
        lab_wins = Counter((ev.get("leader") or {}).get("provider", "") for ev in evals if (ev.get("leader") or {}).get("provider"))
        top_lab = lab_wins.most_common(1)[0][0] if lab_wins else "Frontier"
        highlights = [
            f"{ev['shortName']}: #1 {(ev.get('leader') or {}).get('modelName', 'N/A')} ({(ev.get('leader') or {}).get('scoreDisplay', '')})"
            for ev in evals[:3]
        ]
        png = og_cards.render_year_2027_card(len(evals), int(model_cnt or 0), expl_cnt, top_lab, highlights)
        return (200, "image/png", png) if png else None

    if path == "/og/2026.png":
        evals_data = ml_mod.query_all_evals(conn, range_key="1y")
        evals = evals_data.get("evals") or []
        model_cnt = conn.execute("SELECT COUNT(DISTINCT model_slug) FROM eval_entries").fetchone()[0]
        expl_cnt = len(_public_explainer_articles())
        lab_wins = Counter((ev.get("leader") or {}).get("provider", "") for ev in evals if (ev.get("leader") or {}).get("provider"))
        top_lab = lab_wins.most_common(1)[0][0] if lab_wins else "Frontier"
        highlights = [
            f"{ev['shortName']}: #1 {(ev.get('leader') or {}).get('modelName', 'N/A')} ({(ev.get('leader') or {}).get('scoreDisplay', '')})"
            for ev in evals[:3]
        ]
        png = og_cards.render_year_review_card(len(evals), int(model_cnt or 0), expl_cnt, top_lab, highlights)
        return (200, "image/png", png) if png else None

    if path == "/og/podcasts.png":
        pods = _collect_podcasts()
        shows = len(set(p["show"] for p in pods))
        sample = [p["title"] if p["title"].lower().startswith(p["show"].lower()) else f"{p['show']}: {p['title']}" for p in pods[:3]]
        png = og_cards.render_podcasts_card(len(pods), shows, sample)
        return (200, "image/png", png) if png else None

    if path == "/og/explainers.png":
        items = _public_explainer_articles()
        titles = [str(a.get("title") or "") for a in items[:3]]
        png = og_cards.render_explainers_card(len(items), titles)
        return (200, "image/png", png) if png else None

    if path.startswith("/og/eval/") and path.endswith(".png"):
        slug = path[len("/og/eval/"):-4]
        data = ml_mod.query_single_eval(conn, slug=slug, range_key="1y")
        ev = data.get("eval")
        if not ev:
            return None
        entries = data.get("entries") or []
        ld = entries[0] if entries else {}
        op = next((e for e in entries if e.get("isOpen")), None) or {}
        top_rows = [f"#{e['rank']} {e['modelName']} ({e['provider']}) — {e['scoreDisplay']}" for e in entries[:3]]
        png = og_cards.render_eval_card(
            ev.get("shortName") or slug,
            ev.get("category") or "ML",
            ld.get("modelName") or "",
            ld.get("scoreDisplay") or "",
            op.get("modelName") or "",
            op.get("scoreDisplay") or "",
            len(entries),
            top_rows,
        )
        return (200, "image/png", png) if png else None

    if path.startswith("/og/model/") and path.endswith(".png"):
        slug = path[len("/og/model/"):-4]
        data = ml_mod.query_model_detail(conn, model_slug=slug)
        m = data.get("model")
        if not m:
            return None
        scores = data.get("scores") or []
        pricing = data.get("pricing") or {}
        wins = sum(1 for s in scores if s.get("rank") == 1)
        top_scores = [f"{s.get('evalName')}: #{s.get('rank')} ({s.get('scoreDisplay')})" for s in scores[:3]]
        png = og_cards.render_model_card(
            m.get("name") or slug,
            m.get("provider") or "",
            bool(m.get("isOpen")),
            wins,
            len(scores),
            fmt_price(pricing.get("inputPrice")) if pricing else "—",
            fmt_price(pricing.get("outputPrice")) if pricing else "—",
            top_scores,
        )
        return (200, "image/png", png) if png else None

    if path.startswith("/og/lab/") and path.endswith(".png"):
        slug = path[len("/og/lab/"):-4]
        evals_data = ml_mod.query_all_evals(conn, range_key="1y")
        matched = next((p for p in (evals_data.get("providers") or []) if slugify(p) == slug), None)
        if not matched:
            return None
        rows = conn.execute(
            """
            WITH ranked AS (
                SELECT eval_slug, model_slug, model_name, provider,
                       ROW_NUMBER() OVER (PARTITION BY eval_slug ORDER BY score DESC) AS rk
                FROM eval_entries
            )
            SELECT model_name, SUM(CASE WHEN rk = 1 THEN 1 ELSE 0 END) AS wins, COUNT(DISTINCT eval_slug) AS evs
            FROM ranked WHERE provider = ? GROUP BY model_slug ORDER BY wins DESC, evs DESC LIMIT 5
            """,
            (matched,),
        ).fetchall()
        wins = sum(int(r["wins"] or 0) for r in rows)
        top_m = [f"{r['model_name']} — {r['wins']} #1 wins across {r['evs']} evals" for r in rows[:3]]
        png = og_cards.render_lab_card(matched, wins, len(rows), top_m)
        return (200, "image/png", png) if png else None

    return None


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


def dispatch_seo_request(path: str, conn: sqlite3.Connection, ml_mod: Any) -> Optional[tuple[int, str, Union[str, bytes]]]:
    p = (path or "/").rstrip("/") or "/"
    if p.startswith("/og/") and p.endswith(".png"):
        return render_og_image(p, conn, ml_mod)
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
    if p.startswith("/rss/topic/"):
        tslug = unquote(p.split("/rss/topic/", 1)[1]).strip().lower()
        if tslug.endswith(".xml"):
            tslug = tslug[:-4]
        return render_topic_rss(tslug)
    if p.startswith("/rss/source/"):
        sdom = unquote(p.split("/rss/source/", 1)[1]).strip().lower()
        if sdom.endswith(".xml"):
            sdom = sdom[:-4]
        return render_source_rss(sdom)
    if p.startswith("/rss/"):
        return render_rss(p.split("/rss/", 1)[1])
    if p == "/topics":
        return render_topics_hub(conn, ml_mod)
    if p == "/sources":
        return render_sources_hub(conn, ml_mod)
    if p.startswith("/source/"):
        return render_source_page(conn, ml_mod, p.split("/source/", 1)[1])
    if p == "/podcasts":
        return render_podcasts_hub(conn, ml_mod)
    if p.startswith("/topic/"):
        return render_topic_page(conn, ml_mod, p.split("/topic/", 1)[1])
    if p == "/feed.json":
        return render_json_feed()
    if p == "/network.opml":
        return render_network_opml()
    if p == "/subscribe":
        return render_subscribe_hub(conn, ml_mod)
    if p == "/today":
        return render_today(conn, ml_mod)
    if p == "/archive":
        return render_archive_hub(conn, ml_mod)
    if p.startswith("/daily/"):
        return render_daily_edition(conn, ml_mod, p.split("/daily/", 1)[1])
    if p == "/2026":
        return render_year_review_2026(conn, ml_mod)
    if p == "/2027":
        return render_year_hub_2027(conn, ml_mod)
    if p == "/this-week":
        return render_this_week(conn, ml_mod)
    if p == "/explainers":
        return render_explainers_hub(conn, ml_mod)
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
    if p == "/compare":
        return render_compare_hub(conn, ml_mod)
    if p.startswith("/compare/"):
        return render_compare_page(conn, ml_mod, p.split("/compare/", 1)[1])
    return None
