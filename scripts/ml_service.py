#!/usr/bin/env python3
"""ML News (mlnews.fyi) SQLite store & loopback JSON service.

Ingests live, real-world ML telemetry from:
  1. Epoch AI Benchmarking Hub (https://epoch.ai/data/benchmark_data.zip, CC BY 4.0)
     - 18 frontier benchmarks across Coding, Reasoning, Agents, Science, Arena, Games & Composite ECI
     - Historical frontier SOTA curves, rank-change & takeover events, daily snapshots
  2. OpenRouter Public Models API (https://openrouter.ai/api/v1/models)
     - Live input/output/cached $/1M token pricing, context windows, release dates, modalities
     - Daily price-snapshot diffing to surface silent price drops

Served over loopback HTTP (:8768) for Sharc (`ml-feed.arc`). Browser traffic never
hits third-party APIs directly.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import io
import json
import logging
import math
import os
import re
import sqlite3
import sys
import threading
import time
import urllib.request
import zipfile
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.environ.get("ML_DATA_DIR", ROOT / "arc/news/ml"))
DB_PATH = DATA_DIR / "ml.sqlite3"
EPOCH_ZIP_CACHE = DATA_DIR / "epoch_benchmark_data.zip"
EPOCH_ZIP_URL = "https://epoch.ai/data/benchmark_data.zip"
OPENROUTER_MODELS_URL = "https://openrouter.ai/api/v1/models"
OPENROUTER_RANKINGS_URL = "https://openrouter.ai/rankings"
OPENROUTER_MARKET_SHARE_URL = "https://openrouter.ai/api/frontend/v1/public/stats/rankings/market-share"
OPENROUTER_OPEN_CLOSED_URL = "https://openrouter.ai/api/frontend/v1/public/stats/rankings/open-closed"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analytics_store import AnalyticsStore
from eval_explainers import BENCHMARK_CATALOG

log = logging.getLogger("ml-service")
ANALYTICS = AnalyticsStore(DATA_DIR / "analytics.sqlite3", "ML News", ["mlnews.fyi"])

CATALOG_BY_SLUG = {b["slug"]: b for b in BENCHMARK_CATALOG}

PROVIDER_META = {
    "OpenAI":     {"abbr": "OA", "color": "#18181b", "open": False, "logo": "openai", "mono": True},
    "Anthropic":  {"abbr": "AN", "color": "#c26d1f", "open": False, "logo": "anthropic", "mono": True},
    "Google":     {"abbr": "GG", "color": "#2563eb", "open": False, "logo": "google", "mono": False},
    "DeepSeek":   {"abbr": "DS", "color": "#4f46e5", "open": True,  "logo": "deepseek", "mono": False},
    "Qwen":       {"abbr": "QW", "color": "#7c3aed", "open": True,  "logo": "qwen", "mono": False},
    "xAI":        {"abbr": "xA", "color": "#475569", "open": False, "logo": "xai", "mono": True},
    "Meta":       {"abbr": "MT", "color": "#0284c7", "open": True,  "logo": "meta", "mono": False},
    "Mistral":    {"abbr": "MI", "color": "#ea580c", "open": True,  "logo": "mistral", "mono": False},
    "Z.ai":       {"abbr": "ZA", "color": "#0f766e", "open": True,  "logo": "z-ai", "mono": False},
    "Moonshot":   {"abbr": "KM", "color": "#0d9488", "open": True,  "logo": "moonshot", "mono": True},
    "Cohere":     {"abbr": "CO", "color": "#3f6212", "open": False, "logo": "cohere", "mono": False},
    "Amazon":     {"abbr": "AM", "color": "#b45309", "open": False, "logo": "amazon", "mono": False},
    "NVIDIA":     {"abbr": "NV", "color": "#15803d", "open": True,  "logo": "nvidia", "mono": False},
    "MiniMax":    {"abbr": "MM", "color": "#be185d", "open": True,  "logo": "minimax", "mono": False},
    "ByteDance":  {"abbr": "BD", "color": "#0369a1", "open": False, "logo": "bytedance", "mono": False},
    "Perplexity": {"abbr": "PX", "color": "#1d4ed8", "open": False, "logo": "perplexity", "mono": False},
    "Microsoft":  {"abbr": "MS", "color": "#0369a1", "open": True,  "logo": "microsoft", "mono": False},
    "Tencent":    {"abbr": "TC", "color": "#0284c7", "open": True,  "logo": "tencent", "mono": False},
    "Baidu":      {"abbr": "BA", "color": "#2563eb", "open": True,  "logo": "baidu", "mono": False},
    "StepFun":    {"abbr": "SF", "color": "#1d4ed8", "open": True,  "logo": "stepfun", "mono": False},
    "Upstage":    {"abbr": "UP", "color": "#6d28d9", "open": False, "logo": "upstage", "mono": False},
    "Reka":       {"abbr": "RK", "color": "#334155", "open": False, "logo": "reka", "mono": True},
    "Liquid":     {"abbr": "LQ", "color": "#334155", "open": False, "logo": "liquid", "mono": True},
    "IBM":        {"abbr": "IB", "color": "#1d4ed8", "open": True,  "logo": "ibm", "mono": True},
    "AI21":       {"abbr": "21", "color": "#4f46e5", "open": False, "logo": "ai21", "mono": True},
    "OpenRouter": {"abbr": "OR", "color": "#475569", "open": False, "logo": "openrouter", "mono": True},
    "AI2":        {"abbr": "A2", "color": "#9333ea", "open": True,  "logo": "", "mono": False},
    "Other":      {"abbr": "ML", "color": "#64748b", "open": False, "logo": "", "mono": False},
}

OPEN_ORGS = {"DeepSeek", "Qwen", "Meta", "Mistral", "Z.ai", "Moonshot", "NVIDIA", "AI2", "MiniMax", "Tencent", "Baidu", "StepFun", "IBM"}


def now_ts() -> int:
    return int(time.time())


def today_str() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").strip().lower()).strip("-")
    return s or "model"


def normalize_provider(raw_org: str, model_id: str = "") -> str:
    src = f"{raw_org or ''} {model_id or ''}".lower()
    if "openai" in src or re.search(r"\b(gpt-|o1|o3|o4)", src):
        return "OpenAI"
    if "anthropic" in src or "claude" in src:
        return "Anthropic"
    if "google" in src or "deepmind" in src or "gemini" in src or "gemma" in src or "lyria" in src:
        return "Google"
    if "deepseek" in src:
        return "DeepSeek"
    if "alibaba" in src or "qwen" in src or "qwq" in src:
        return "Qwen"
    if "xai" in src or "x-ai" in src or "grok" in src:
        return "xAI"
    if "meta" in src or "llama" in src:
        return "Meta"
    if "mistral" in src or "pixtral" in src or "codestral" in src or "devstral" in src:
        return "Mistral"
    if "zhipu" in src or "z-ai" in src or "z.ai" in src or "glm-" in src:
        return "Z.ai"
    if "moonshot" in src or "kimi" in src:
        return "Moonshot"
    if "cohere" in src or "command-" in src:
        return "Cohere"
    if "amazon" in src or "nova-" in src:
        return "Amazon"
    if "nvidia" in src or "nemotron" in src:
        return "NVIDIA"
    if "minimax" in src:
        return "MiniMax"
    if "bytedance" in src or "doubao" in src or "seed-" in src:
        return "ByteDance"
    if "allen" in src or "olmo" in src or "ai2" in src:
        return "AI2"
    if "perplexity" in src or "sonar" in src:
        return "Perplexity"
    if "microsoft" in src or "phi-" in src:
        return "Microsoft"
    if "tencent" in src or "hunyuan" in src or "hy4-" in src:
        return "Tencent"
    if "baidu" in src or "ernie" in src:
        return "Baidu"
    if "stepfun" in src or "step-" in src:
        return "StepFun"
    if "upstage" in src or "solar-" in src:
        return "Upstage"
    if "reka" in src:
        return "Reka"
    if "liquid" in src or "lfm-" in src:
        return "Liquid"
    if "ibm" in src or "granite" in src:
        return "IBM"
    if "ai21" in src or "jamba" in src:
        return "AI21"
    if "openrouter" in src:
        return "OpenRouter"
    return "Other"


def strip_effort_suffix(raw_name: str) -> tuple[str, str]:
    """Split Epoch model_version into (base_model_key, effort_label)."""
    s = (raw_name or "").strip()
    effort = ""
    m = re.search(r"_(max|xhigh|high|medium|med|low|minimal|none|unknown|thinking|non-thinking|\d+k)$", s, re.I)
    if m:
        effort = m.group(1).lower()
        s = s[: m.start()]
    if effort == "unknown":
        effort = ""
    return s, effort


def prettify_model_name(raw_base: str) -> str:
    s = (raw_base or "").strip()
    if not s:
        return "Unknown Model"
    # If already nicely formatted (has uppercase + spaces, like ECI Display name)
    if " " in s and any(c.isupper() for c in s):
        return s
    # Strip trailing date stamps like -2026-04-16 or -20250514 or -1214
    s = re.sub(r"-(?:20\d{2}-?\d{2}-?\d{2})$", "", s)
    s = s.replace("_", " ").replace("-", " ")
    tokens = s.split()
    out = []
    for t in tokens:
        low = t.lower()
        if low == "gpt":
            out.append("GPT")
        elif low == "glm":
            out.append("GLM")
        elif low == "deepseek":
            out.append("DeepSeek")
        elif low == "qwen" or low.startswith("qwen"):
            out.append("Qwen" + t[4:])
        elif low in ("r1", "v2", "v3", "v4", "o1", "o3", "o4", "pro", "max", "mini", "nano", "flash", "lite", "ultra", "coder"):
            out.append(t.upper() if len(t) <= 2 else t.capitalize())
        elif re.match(r"^\d+[ab]$", low):
            out.append(t.upper())
        elif re.match(r"^v\d", low):
            out.append(t.upper())
        else:
            out.append(t[0].upper() + t[1:] if t else t)
    res = " ".join(out)
    # Re-join dotted version patterns like "Claude Fable 5 2" -> "Claude Fable 5.2"
    res = re.sub(r"\b(\d+)\s+(\d+)\b", r"\1.\2", res)
    res = re.sub(r"\bGPT\s+(\d)", r"GPT-\1", res)
    res = re.sub(r"\bGLM\s+(\d)", r"GLM-\1", res)
    res = re.sub(r"\bDeepSeek\s+(V\d|R\d)", r"DeepSeek-\1", res)
    return res


def canonical_match_key(name: str) -> str:
    """Aggressive key for matching Epoch AI model names to OpenRouter IDs."""
    s = (name or "").lower()
    if "/" in s:
        s = s.split("/", 1)[1]
    s = re.sub(r":.*$", "", s)
    s = re.sub(r"_(max|xhigh|high|medium|low|unknown|thinking)$", "", s)
    s = re.sub(r"\b(preview|beta|instruct|chat|it|20\d{2}[-]?\d{2}[-]?\d{2}|20\d{6}|\d{4})\b", "", s)
    return re.sub(r"[^a-z0-9]+", "", s)


def is_open_weight(provider: str, model_id: str = "", raw_name: str = "") -> bool:
    s = f"{model_id} {raw_name}".lower()
    if any(k in s for k in ("gemma", "gpt-oss", "llama", "deepseek", "qwen", "qwq", "mistral", "mixtral", "olmo", "nemotron", "glm-4", "glm-5", "kimi", "phi-")):
        if "gemini" not in s and "qwen4-max" not in s and "qwen-max" not in s:
            return True
    return provider in OPEN_ORGS and "max" not in s


def fmt_score(val: float | None, unit: str, precision: int = 1) -> str:
    if val is None or not math.isfinite(val):
        return "—"
    if unit == "%":
        return f"{val:.{precision}f}%"
    if unit == "$":
        return f"${val:,.0f}"
    if unit == "Elo":
        return f"{val:.0f}"
    if unit == "min":
        mins = int(round(val))
        if mins >= 60:
            return f"{mins // 60}h {mins % 60:02d}m"
        return f"{mins}m"
    return f"{val:.{precision}f}"


def fmt_delta(delta: float | None, unit: str) -> str:
    if delta is None or not math.isfinite(delta) or abs(delta) < 0.05:
        return "0"
    sign = "+" if delta > 0 else ""
    if unit == "%":
        return f"{sign}{delta:.1f} pts"
    if unit == "$":
        return f"{sign}${delta:,.0f}"
    if unit == "Elo":
        return f"{sign}{delta:.0f} Elo"
    if unit == "min":
        mins = int(round(delta))
        if abs(mins) >= 60:
            return f"{sign}{mins // 60}h {abs(mins) % 60}m"
        return f"{sign}{mins}m"
    return f"{sign}{delta:.1f}"


def fmt_ctx(n: int | None) -> str:
    if not n or n <= 0:
        return "—"
    if n >= 1_000_000:
        m = n / 1_000_000
        return f"{m:.1f}M".replace(".0M", "M")
    if n >= 1_000:
        return f"{round(n / 1000)}K"
    return str(n)


def connect(db_path: Path = DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=20)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    init_schema(conn)
    try:
        conn.execute("ALTER TABLE eval_entries ADD COLUMN meta_json TEXT NOT NULL DEFAULT '{}'")
    except sqlite3.OperationalError:
        pass
    try:
        conn.execute("ALTER TABLE openrouter_models ADD COLUMN tags_json TEXT NOT NULL DEFAULT '[]'")
    except sqlite3.OperationalError:
        pass
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS eval_entries (
            eval_slug TEXT NOT NULL,
            model_slug TEXT NOT NULL,
            model_name TEXT NOT NULL,
            raw_model TEXT NOT NULL,
            provider TEXT NOT NULL,
            is_open INTEGER NOT NULL DEFAULT 0,
            score REAL NOT NULL,
            effort TEXT NOT NULL DEFAULT '',
            release_date TEXT NOT NULL DEFAULT '',
            match_key TEXT NOT NULL DEFAULT '',
            meta_json TEXT NOT NULL DEFAULT '{}',
            updated_at INTEGER NOT NULL,
            PRIMARY KEY (eval_slug, model_slug)
        );
        CREATE INDEX IF NOT EXISTS idx_eval_entries_eval ON eval_entries(eval_slug, score DESC);
        CREATE INDEX IF NOT EXISTS idx_eval_entries_provider ON eval_entries(provider, eval_slug);
        CREATE INDEX IF NOT EXISTS idx_eval_entries_match ON eval_entries(match_key);

        CREATE TABLE IF NOT EXISTS eval_snapshots (
            snapshot_date TEXT NOT NULL,
            eval_slug TEXT NOT NULL,
            model_slug TEXT NOT NULL,
            rank INTEGER NOT NULL,
            score REAL NOT NULL,
            PRIMARY KEY (snapshot_date, eval_slug, model_slug)
        );

        CREATE TABLE IF NOT EXISTS eval_events (
            id TEXT PRIMARY KEY,
            event_date TEXT NOT NULL,
            event_type TEXT NOT NULL,
            eval_slug TEXT NOT NULL,
            eval_name TEXT NOT NULL,
            model_slug TEXT NOT NULL,
            model_name TEXT NOT NULL,
            provider TEXT NOT NULL,
            prev_model_name TEXT NOT NULL DEFAULT '',
            score REAL NOT NULL,
            delta REAL NOT NULL DEFAULT 0,
            summary TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS openrouter_models (
            id TEXT PRIMARY KEY,
            slug TEXT NOT NULL,
            name TEXT NOT NULL,
            provider TEXT NOT NULL,
            is_open INTEGER NOT NULL DEFAULT 0,
            modality TEXT NOT NULL DEFAULT 'Text',
            context_length INTEGER NOT NULL DEFAULT 0,
            input_price_1m REAL NOT NULL DEFAULT 0,
            output_price_1m REAL NOT NULL DEFAULT 0,
            cached_price_1m REAL,
            blended_price_1m REAL NOT NULL DEFAULT 0,
            created_ts INTEGER NOT NULL DEFAULT 0,
            created_date TEXT NOT NULL DEFAULT '',
            description TEXT NOT NULL DEFAULT '',
            match_key TEXT NOT NULL DEFAULT '',
            updated_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_or_provider ON openrouter_models(provider);
        CREATE INDEX IF NOT EXISTS idx_or_created ON openrouter_models(created_ts DESC);
        CREATE INDEX IF NOT EXISTS idx_or_match ON openrouter_models(match_key);

        CREATE TABLE IF NOT EXISTS price_snapshots (
            snapshot_date TEXT NOT NULL,
            model_id TEXT NOT NULL,
            input_price_1m REAL NOT NULL,
            output_price_1m REAL NOT NULL,
            blended_price_1m REAL NOT NULL,
            PRIMARY KEY (snapshot_date, model_id)
        );

        CREATE TABLE IF NOT EXISTS sync_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS openrouter_traffic (
            key TEXT PRIMARY KEY,
            payload_json TEXT NOT NULL,
            updated_at INTEGER NOT NULL
        );
        """
    )


def fetch_bytes(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "mlnews-fyi/1.0 (+https://mlnews.fyi)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _safe_float(v: Any) -> float | None:
    try:
        f = float(str(v).strip())
        return f if math.isfinite(f) else None
    except Exception:
        return None


def _fmt_cost(v: float | None) -> str:
    if v is None or v < 0:
        return ""
    if v == 0:
        return "$0"
    if v < 0.01:
        return f"${v:.4f}"
    if v < 1:
        return f"${v:.2f}"
    if v < 100:
        return f"${v:.2f}"
    return f"${v:,.0f}"


def _fmt_tokens_short(v: float | None) -> str:
    if v is None or v <= 0:
        return ""
    if v >= 1_000_000:
        return f"{v / 1_000_000:.1f}M tok"
    if v >= 1_000:
        return f"{round(v / 1_000)}K tok"
    return f"{int(v)} tok"


def extract_eval_row_meta(slug: str, r: dict[str, str], scale: float, unit: str) -> dict[str, Any]:
    """Extract rich eval-specific fields (eval cost, harness, CI, tokens, steps, logs) from raw Epoch CSV row."""
    meta: dict[str, Any] = {}

    # Eval run/task cost
    for col, suffix in (
        ("Cost per task", "/task"),
        ("Average cost (USD)", "/task"),
        ("Cost per run", "/run"),
        ("Cost", " total"),
    ):
        v = _safe_float(r.get(col))
        if v is not None and v > 0:
            meta["evalCost"] = _fmt_cost(v) + suffix
            meta["evalCostVal"] = round(v, 4)
            break

    # Harness / Agent / Reasoning level
    harness = (r.get("Harness") or r.get("Agent") or "").strip()
    if harness:
        meta["harness"] = harness
    rlevel = (r.get("Reasoning level") or r.get("Reasoning effort") or "").strip()
    if rlevel and rlevel.lower() != "unknown":
        meta["reasoning"] = rlevel

    # Standard error / Confidence interval
    se = _safe_float(r.get("stderr") or r.get("Accuracy SE") or r.get("Pass@1 Standard Error"))
    if se is not None and se > 0:
        se_scaled = se * 100.0 if (scale == 100.0 and se <= 0.5) else se
        meta["se"] = f"±{se_scaled:.1f}%" if unit == "%" else f"±{se_scaled:.1f}"

    ci_lo = _safe_float(r.get("eci_ci_low") or r.get("Score 95% CI low") or r.get("95% CI Low") or r.get("CI_low"))
    ci_hi = _safe_float(r.get("eci_ci_high") or r.get("Score 95% CI high") or r.get("95% CI High") or r.get("CI_high"))
    if ci_lo is not None and ci_hi is not None:
        if scale == 100.0 and ci_hi <= 1.05:
            meta["ci"] = f"{ci_lo*100:.1f}–{ci_hi*100:.1f}%"
        elif unit == "min":
            meta["ci"] = f"{fmt_score(ci_lo, 'min')}–{fmt_score(ci_hi, 'min')}"
        elif unit == "Elo":
            meta["ci"] = f"{ci_lo:.0f}–{ci_hi:.0f}"
        else:
            meta["ci"] = f"{ci_lo:.1f}–{ci_hi:.1f}"

    # Benchmark-specific rich stats
    if slug == "cursorbench":
        tok = _safe_float(r.get("Tokens per task"))
        steps = _safe_float(r.get("Steps per task"))
        parts = []
        if tok:
            parts.append(_fmt_tokens_short(tok))
        if steps:
            parts.append(f"{int(round(steps))} steps")
        if parts:
            meta["detail"] = " · ".join(parts)
    elif slug == "frontierswe":
        b5 = _safe_float(r.get("Best@5"))
        dur = _safe_float(r.get("Average duration (hours)"))
        parts = []
        if b5 is not None:
            parts.append(f"Best@5 {b5*100:.1f}%")
        if dur is not None and dur > 0:
            parts.append(f"{dur:.1f}h avg")
        if parts:
            meta["detail"] = " · ".join(parts)
    elif slug == "metr-horizon":
        h80 = _safe_float(r.get("Time Horizon (80%)"))
        avg = _safe_float(r.get("average_score"))
        if h80 is not None and h80 > 0:
            meta["detail"] = f"80% horizon: {fmt_score(h80, 'min')}"
        if avg is not None:
            meta["extra"] = f"Avg {avg*100:.1f}%"
    elif slug == "weirdml-v3":
        mx = _safe_float(r.get("Max performance"))
        if mx is not None:
            meta["detail"] = f"Peak {mx*100:.1f}%"
    elif slug == "webdev-arena":
        votes = _safe_float(r.get("Votes"))
        if votes is not None and votes > 0:
            meta["detail"] = f"{int(votes):,} votes"
    elif slug == "apex-agents":
        ms = _safe_float(r.get("Mean score"))
        if ms is not None:
            meta["detail"] = f"Mean {ms*100:.1f}%"
    elif slug == "epoch-eci":
        acc = (r.get("Model accessibility") or "").strip()
        if acc:
            meta["detail"] = acc

    # Direct inspect log viewer URL (real model transcripts on logs.epoch.ai!)
    log_url = (r.get("Log viewer") or "").strip()
    if log_url.startswith("http"):
        meta["logUrl"] = log_url

    # Run date if available
    started = (r.get("Started at") or r.get("Run date") or r.get("Last updated") or "").strip()[:10]
    if started:
        meta["runDate"] = started

    return meta


def sync_epoch_benchmarks(conn: sqlite3.Connection, force_download: bool = False) -> dict[str, Any]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    need_dl = force_download or not EPOCH_ZIP_CACHE.exists() or (time.time() - EPOCH_ZIP_CACHE.stat().st_mtime > 6 * 3600)
    if need_dl:
        try:
            raw = fetch_bytes(EPOCH_ZIP_URL, timeout=25)
            tmp = EPOCH_ZIP_CACHE.with_suffix(".zip.tmp")
            tmp.write_bytes(raw)
            tmp.replace(EPOCH_ZIP_CACHE)
            log.info("Downloaded Epoch AI benchmark_data.zip (%d bytes)", len(raw))
        except Exception as e:
            log.warning("Epoch AI download failed (%s); falling back to cache if present", e)
            if not EPOCH_ZIP_CACHE.exists():
                return {"ok": False, "error": str(e)}

    z = zipfile.ZipFile(EPOCH_ZIP_CACHE)
    names = set(z.namelist())
    ts = now_ts()
    snap_day = today_str()
    total_rows = 0
    evals_loaded = 0

    # Also build a release_date lookup across all CSVs for ECI (which lacks Release date column)
    release_dates_by_key: dict[str, str] = {}

    # First pass: collect release dates from CSVs that have them
    for spec in BENCHMARK_CATALOG:
        fn = spec["csv_file"]
        if fn not in names:
            continue
        with z.open(fn) as f:
            for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", errors="replace")):
                rd = (r.get("Release date") or "").strip()[:10]
                if not rd:
                    continue
                base, _ = strip_effort_suffix(r.get(spec["model_col"]) or "")
                mk = canonical_match_key(base)
                if mk and (mk not in release_dates_by_key or rd > release_dates_by_key[mk]):
                    release_dates_by_key[mk] = rd

    # Second pass: parse each curated benchmark
    for spec in BENCHMARK_CATALOG:
        fn = spec["csv_file"]
        if fn not in names:
            continue
        slug = spec["slug"]
        scale = float(spec["scale"])
        best_by_model: dict[str, dict[str, Any]] = {}

        with z.open(fn) as f:
            reader = csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", errors="replace"))
            for r in reader:
                raw_score = (r.get(spec["score_col"]) or "").strip()
                if not raw_score:
                    continue
                try:
                    val = float(raw_score)
                except ValueError:
                    continue
                if not math.isfinite(val):
                    continue
                # Auto-guard scale: if scale=100 but score already > 1.5, don't double-multiply
                score = val * scale if (scale == 100.0 and val <= 1.05) else val

                raw_model = (r.get(spec["model_col"]) or "").strip()
                if not raw_model:
                    continue
                display_col = spec.get("display_col")
                base_raw, effort = strip_effort_suffix(raw_model)
                display_name = (r.get(display_col) or "").strip() if display_col else ""
                if not display_name:
                    display_name = prettify_model_name(base_raw)

                org_raw = (r.get(spec.get("org_col") or "Organization") or "").strip()
                provider = normalize_provider(org_raw, raw_model)
                model_slug = slugify(base_raw if not display_col else display_name)
                mk = canonical_match_key(display_name)
                rdate = (r.get(spec.get("date_col") or "Release date") or r.get("date") or "").strip()[:10]
                if not rdate and mk in release_dates_by_key:
                    rdate = release_dates_by_key[mk]
                open_flag = 1 if is_open_weight(provider, raw_model, display_name) else 0
                row_meta = extract_eval_row_meta(slug, r, scale, spec["unit"])

                # Keep highest score per canonical model on this eval
                prev = best_by_model.get(model_slug)
                if prev is None or score > prev["score"]:
                    best_by_model[model_slug] = {
                        "eval_slug": slug,
                        "model_slug": model_slug,
                        "model_name": display_name,
                        "raw_model": raw_model,
                        "provider": provider,
                        "is_open": open_flag,
                        "score": score,
                        "effort": effort,
                        "release_date": rdate,
                        "match_key": mk,
                        "meta_json": json.dumps(row_meta, ensure_ascii=False),
                    }

        if not best_by_model:
            continue

        evals_loaded += 1
        conn.execute("DELETE FROM eval_entries WHERE eval_slug = ?", (slug,))
        ranked = sorted(best_by_model.values(), key=lambda x: x["score"], reverse=True)
        for rank, item in enumerate(ranked, start=1):
            conn.execute(
                """INSERT INTO eval_entries
                   (eval_slug, model_slug, model_name, raw_model, provider, is_open, score, effort, release_date, match_key, meta_json, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    item["eval_slug"], item["model_slug"], item["model_name"], item["raw_model"],
                    item["provider"], item["is_open"], item["score"], item["effort"],
                    item["release_date"], item["match_key"], item["meta_json"], ts,
                ),
            )
            conn.execute(
                """INSERT OR REPLACE INTO eval_snapshots
                   (snapshot_date, eval_slug, model_slug, rank, score)
                   VALUES (?, ?, ?, ?, ?)""",
                (snap_day, slug, item["model_slug"], rank, item["score"]),
            )
            total_rows += 1

        # Rebuild takeover / SOTA movement events from real release_date history
        _record_frontier_events(conn, spec, ranked)

    conn.execute(
        "INSERT OR REPLACE INTO sync_meta(key, value, updated_at) VALUES ('epoch_synced_at', ?, ?)",
        (datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), ts),
    )
    conn.commit()
    return {"ok": True, "evals": evals_loaded, "rows": total_rows}


def _record_frontier_events(conn: sqlite3.Connection, spec: dict[str, Any], ranked: list[dict[str, Any]]) -> None:
    """Detect real historical #1 takeovers and open-weight breakthroughs from release dates."""
    slug = spec["slug"]
    unit = spec["unit"]
    precision = spec["precision"]
    dated = [r for r in ranked if r["release_date"] and len(r["release_date"]) == 10]
    dated.sort(key=lambda r: (r["release_date"], r["score"]))

    conn.execute("DELETE FROM eval_events WHERE eval_slug = ?", (slug,))
    best_all = None
    best_open = None
    events = []

    for item in dated:
        # Overall #1 takeover
        if best_all is None or item["score"] > best_all["score"] + 0.05:
            if best_all is not None:
                delta = item["score"] - best_all["score"]
                events.append((
                    f"{slug}-all-{item['release_date']}-{item['model_slug']}",
                    item["release_date"],
                    "NEW_LEADER",
                    slug,
                    spec["name"],
                    item["model_slug"],
                    item["model_name"],
                    item["provider"],
                    best_all["model_name"],
                    item["score"],
                    delta,
                    f"{item['model_name']} ({item['provider']}) took #1 at {fmt_score(item['score'], unit, precision)} ({fmt_delta(delta, unit)} over {best_all['model_name']})",
                ))
            best_all = item

        # Open-weight #1 breakthrough
        if item["is_open"] and (best_open is None or item["score"] > best_open["score"] + 0.1):
            if best_open is not None:
                delta = item["score"] - best_open["score"]
                events.append((
                    f"{slug}-open-{item['release_date']}-{item['model_slug']}",
                    item["release_date"],
                    "NEW_OPEN_LEADER",
                    slug,
                    spec["name"],
                    item["model_slug"],
                    item["model_name"],
                    item["provider"],
                    best_open["model_name"],
                    item["score"],
                    delta,
                    f"{item['model_name']} set new Open #1 at {fmt_score(item['score'], unit, precision)} ({fmt_delta(delta, unit)})",
                ))
            best_open = item

    # Keep the 12 most recent meaningful events per eval
    for ev in events[-12:]:
        conn.execute(
            """INSERT OR REPLACE INTO eval_events
               (id, event_date, event_type, eval_slug, eval_name, model_slug, model_name, provider, prev_model_name, score, delta, summary)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            ev,
        )


def sync_openrouter_models(conn: sqlite3.Connection) -> dict[str, Any]:
    ts = now_ts()
    snap_day = today_str()
    try:
        raw = fetch_bytes(OPENROUTER_MODELS_URL, timeout=15)
        payload = json.loads(raw.decode("utf-8"))
        models = payload.get("data") or []
    except Exception as e:
        log.warning("OpenRouter sync failed: %s", e)
        return {"ok": False, "error": str(e)}

    saved = 0
    for m in models:
        mid = (m.get("id") or "").strip()
        if not mid or ":free" in mid or ":batch" in mid or ":nitro" in mid or ":floor" in mid or ":extended" in mid or ":tee" in mid:
            continue
        pricing = m.get("pricing") or {}
        try:
            pin = float(pricing.get("prompt") or 0) * 1_000_000
            pout = float(pricing.get("completion") or 0) * 1_000_000
        except (TypeError, ValueError):
            continue
        if pin < 0 or pout < 0:
            continue
        pcached = None
        if pricing.get("input_cache_read") not in (None, ""):
            try:
                v = float(pricing["input_cache_read"]) * 1_000_000
                if v >= 0:
                    pcached = v
            except (TypeError, ValueError):
                pass
        # Standard 3:1 input:output blended cost per 1M tokens
        blended = (pin * 3.0 + pout) / 4.0

        name = (m.get("name") or mid).strip()
        # Strip "Provider: " prefix from OpenRouter display names
        if ":" in name:
            name = name.split(":", 1)[1].strip()
        provider = normalize_provider(mid.split("/", 1)[0], mid)
        open_flag = 1 if is_open_weight(provider, mid, name) else 0
        arch = m.get("architecture") or {}
        mod_raw = (arch.get("modality") or "text->text").lower()
        if "image" in mod_raw and "->image" in mod_raw:
            modality = "Image"
        elif "video" in mod_raw:
            modality = "Video"
        elif "audio" in mod_raw:
            modality = "Audio"
        elif "image" in mod_raw:
            modality = "Multimodal"
        elif "coder" in mid.lower() or "code" in mid.lower():
            modality = "Coding"
        else:
            modality = "Text"

        ctx = int(m.get("context_length") or 0)
        created = int(m.get("created") or 0)
        cdate = datetime.datetime.fromtimestamp(created, datetime.timezone.utc).strftime("%Y-%m-%d") if created > 1_600_000_000 else ""
        desc = (m.get("description") or "").strip()
        desc = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", desc)
        desc = re.sub(r"\s+", " ", desc).strip()
        if len(desc) > 260:
            desc = desc[:257].rsplit(" ", 1)[0] + "…"
        mk = canonical_match_key(mid)

        # Build crisp capability / release tags from OpenRouter architecture + supported_parameters
        in_mods = {str(x).lower() for x in (arch.get("input_modalities") or [])}
        out_mods = {str(x).lower() for x in (arch.get("output_modalities") or [])}
        params = {str(x).lower() for x in (m.get("supported_parameters") or [])}
        tags: list[str] = []
        if params & {"reasoning", "include_reasoning", "reasoning_effort"} or any(k in mid.lower() for k in ("thinking", "reason", "-r1", "o3", "o4")):
            tags.append("Reasoning")
        if "image" in out_mods:
            tags.append("Image Gen")
        elif "image" in in_mods:
            tags.append("Vision")
        if "video" in in_mods or "video" in out_mods:
            tags.append("Video")
        if "audio" in in_mods or "audio" in out_mods:
            tags.append("Audio")
        if "coder" in mid.lower() or "code" in mid.lower():
            tags.append("Coding")
        if params & {"tools", "tool_choice", "parallel_tool_calls"}:
            tags.append("Tool Use")
        if ctx >= 500_000:
            tags.append("1M+ Ctx" if ctx >= 950_000 else f"{ctx // 1000}K Ctx")
        if blended == 0 and pin == 0 and pout == 0:
            tags.append("Free")
        tags_json = json.dumps(tags[:5], ensure_ascii=False)

        conn.execute(
            """INSERT OR REPLACE INTO openrouter_models
               (id, slug, name, provider, is_open, modality, context_length, input_price_1m, output_price_1m, cached_price_1m, blended_price_1m, created_ts, created_date, description, match_key, tags_json, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (mid, slugify(mid.split("/", 1)[-1]), name, provider, open_flag, modality, ctx, pin, pout, pcached, blended, created, cdate, desc, mk, tags_json, ts),
        )
        conn.execute(
            """INSERT OR REPLACE INTO price_snapshots
               (snapshot_date, model_id, input_price_1m, output_price_1m, blended_price_1m)
               VALUES (?, ?, ?, ?, ?)""",
            (snap_day, mid, pin, pout, blended),
        )
        saved += 1

    conn.execute(
        "INSERT OR REPLACE INTO sync_meta(key, value, updated_at) VALUES ('openrouter_synced_at', ?, ?)",
        (datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), ts),
    )
    conn.commit()
    return {"ok": True, "models": saved}


def _fmt_big_num(n: float | int, suffix: str = "") -> str:
    v = float(n or 0)
    if v >= 1e12:
        return f"{v / 1e12:.2f}T{suffix}" if v < 1e13 else f"{v / 1e12:.1f}T{suffix}"
    if v >= 1e9:
        return f"{v / 1e9:.2f}B{suffix}" if v < 1e10 else f"{v / 1e9:.1f}B{suffix}"
    if v >= 1e6:
        return f"{v / 1e6:.1f}M{suffix}"
    if v >= 1e3:
        return f"{v / 1e3:.0f}K{suffix}"
    return f"{int(round(v))}{suffix}"


def sync_openrouter_traffic(conn: sqlite3.Connection) -> dict[str, Any]:
    """Fetch live OpenRouter weekly token rankings, top apps, category share, and speed telemetry."""
    ts = now_ts()
    try:
        req = urllib.request.Request(
            OPENROUTER_RANKINGS_URL,
            headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            html = resp.read().decode("utf-8", "replace")
    except Exception as e:
        log.warning("OpenRouter rankings fetch failed: %s", e)
        return {"ok": False, "error": str(e)}

    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html, re.S)
    parts = []
    for c in chunks:
        try:
            parts.append(json.loads('"' + c + '"'))
        except Exception:
            parts.append(c)
    joined = "".join(parts)

    dec = json.JSONDecoder()
    pos = 0
    queries: dict[str, Any] = {}
    while True:
        idx = joined.find('"queries":[', pos)
        if idx < 0:
            break
        try:
            arr, end = dec.raw_decode(joined, idx + len('"queries":'))
            for q in arr:
                qk = q.get("queryKey")
                queries[json.dumps(qk)] = q.get("state", {}).get("data")
            pos = end
        except Exception:
            pos = idx + 10

    model_links: dict[str, Any] = {}
    ml_idx = joined.find('"modelLinks":{')
    if ml_idx >= 0:
        try:
            model_links, _ = dec.raw_decode(joined, ml_idx + len('"modelLinks":'))
        except Exception:
            pass

    raw_models = []
    for k, v in queries.items():
        if '"models"' in k and isinstance(v, list):
            raw_models = v
            break
    raw_perf = queries.get('["rankings", "performance"]') or []
    raw_apps = queries.get('["rankings", "apps"]') or {}
    raw_task_spend = queries.get('["rankings", "taskSpend"]') or {}

    if not raw_models:
        log.warning("OpenRouter rankings parsed 0 models")
        return {"ok": False, "error": "No rankings models found"}

    perf_by_id: dict[str, dict[str, Any]] = {}
    for p in raw_perf:
        if isinstance(p, dict) and p.get("slug"):
            perf_by_id[p["slug"]] = p

    or_by_key: dict[str, sqlite3.Row] = {}
    for orow in conn.execute("SELECT id, slug, name, provider, is_open, match_key FROM openrouter_models").fetchall():
        if orow["match_key"] and orow["match_key"] not in or_by_key:
            or_by_key[orow["match_key"]] = orow

    top_models = []
    as_of_date = ""
    for m in raw_models:
        if not isinstance(m, dict):
            continue
        perma = (m.get("model_permaslug") or "").strip()
        if not perma:
            continue
        if not as_of_date and m.get("date"):
            as_of_date = str(m["date"])[:10]
        prompt_tok = int(m.get("total_prompt_tokens") or 0)
        comp_tok = int(m.get("total_completion_tokens") or 0)
        total_tok = prompt_tok + comp_tok
        reqs = int(m.get("count") or 0)
        chg = m.get("change")
        chg_pct = round(float(chg) * 100.0, 1) if chg is not None else None

        link_info = model_links.get(perma) or model_links.get(f"{perma}:free") or {}
        perf = perf_by_id.get(perma) or {}
        author = link_info.get("author") or (perma.split("/", 1)[0] if "/" in perma else "")
        provider = normalize_provider(author, perma)

        raw_name = link_info.get("shortName") or perf.get("name") or ""
        if ":" in raw_name:
            raw_name = raw_name.split(":", 1)[1].strip()
        if not raw_name:
            raw_name = prettify_model_name(perma.split("/", 1)[-1])

        mk = canonical_match_key(perma)
        or_match = or_by_key.get(mk)
        model_slug = or_match["slug"] if or_match else slugify(perma.split("/", 1)[-1])
        is_open = bool(or_match["is_open"]) if or_match else is_open_weight(provider, perma, raw_name)

        tps = perf.get("p50_throughput")
        lat_ms = perf.get("p50_latency")
        top_models.append({
            "permaslug": perma,
            "modelSlug": model_slug,
            "name": raw_name,
            "provider": provider,
            "isOpen": is_open,
            "totalTokens": total_tok,
            "totalTokensDisplay": _fmt_big_num(total_tok),
            "promptTokens": prompt_tok,
            "completionTokens": comp_tok,
            "requests": reqs,
            "requestsDisplay": _fmt_big_num(reqs),
            "changePct": chg_pct,
            "throughput": round(float(tps)) if tps else None,
            "latencyMs": round(float(lat_ms)) if lat_ms else None,
            "href": ("https://openrouter.ai" + link_info["href"]) if link_info.get("href") else ("https://openrouter.ai/" + perma),
        })

    top_models.sort(key=lambda x: x["totalTokens"], reverse=True)
    sum_tokens = sum(m["totalTokens"] for m in top_models) or 1
    sum_reqs = sum(m["requests"] for m in top_models)
    max_tok = top_models[0]["totalTokens"] if top_models else 1
    for rank, m in enumerate(top_models, 1):
        m["rank"] = rank
        m["sharePct"] = round((m["totalTokens"] / sum_tokens) * 100.0, 1)
        m["barPct"] = max(3, round((m["totalTokens"] / max_tok) * 100.0))

    lab_agg: dict[str, dict[str, Any]] = {}
    for m in top_models:
        p = m["provider"]
        if p not in lab_agg:
            lab_agg[p] = {"provider": p, "totalTokens": 0, "requests": 0, "modelsCount": 0, "topModel": m["name"]}
        lab_agg[p]["totalTokens"] += m["totalTokens"]
        lab_agg[p]["requests"] += m["requests"]
        lab_agg[p]["modelsCount"] += 1
    by_lab = sorted(lab_agg.values(), key=lambda x: x["totalTokens"], reverse=True)
    max_lab = by_lab[0]["totalTokens"] if by_lab else 1
    for lab in by_lab:
        lab["totalTokensDisplay"] = _fmt_big_num(lab["totalTokens"])
        lab["requestsDisplay"] = _fmt_big_num(lab["requests"])
        lab["sharePct"] = round((lab["totalTokens"] / sum_tokens) * 100.0, 1)
        lab["barPct"] = max(4, round((lab["totalTokens"] / max_lab) * 100.0))

    week_apps_raw = raw_apps.get("week") if isinstance(raw_apps, dict) else []
    top_apps = []
    for a in (week_apps_raw or [])[:15]:
        if not isinstance(a, dict):
            continue
        app = a.get("app") or {}
        tok = int(a.get("total_tokens") or 0)
        reqs = int(a.get("total_requests") or 0)
        title = (app.get("title") or app.get("slug") or f"App #{a.get('app_id')}").strip()
        top_apps.append({
            "rank": int(a.get("rank") or len(top_apps) + 1),
            "title": title,
            "slug": app.get("slug") or "",
            "url": app.get("origin_url") or "",
            "categories": [str(c).replace("-", " ") for c in (app.get("categories") or [])[:3]],
            "totalTokens": tok,
            "totalTokensDisplay": _fmt_big_num(tok),
            "requests": reqs,
            "requestsDisplay": _fmt_big_num(reqs),
        })
    top_apps.sort(key=lambda x: x["totalTokens"], reverse=True)
    max_app_tok = top_apps[0]["totalTokens"] if top_apps else 1
    for idx, a in enumerate(top_apps, 1):
        a["rank"] = idx
        a["barPct"] = max(4, round((a["totalTokens"] / max_app_tok) * 100.0))

    tok_cats = ((raw_task_spend.get("tokens") or {}).get("macroCategories") or []) if isinstance(raw_task_spend, dict) else []
    spend_by_key = {
        c.get("key"): round(float(c.get("spendShare") or 0) * 100.0, 1)
        for c in (((raw_task_spend.get("spend") or {}).get("macroCategories") or []) if isinstance(raw_task_spend, dict) else [])
        if isinstance(c, dict)
    }
    categories = []
    for c in tok_cats:
        if not isinstance(c, dict):
            continue
        key = c.get("key") or ""
        t_share = round(float(c.get("spendShare") or 0) * 100.0, 1)
        categories.append({
            "key": key,
            "label": c.get("label") or key.title(),
            "tokenSharePct": t_share,
            "spendSharePct": spend_by_key.get(key, t_share),
            "deltaPp": round(float(c.get("deltaPp") or 0), 1) if c.get("deltaPp") is not None else None,
        })
    categories.sort(key=lambda x: x["tokenSharePct"], reverse=True)

    # Fetch 52-week live historical OpenRouter market-share & open/closed stacked area series!
    charts = _fetch_openrouter_market_share_charts(conn)

    payload = {
        "asOfDate": as_of_date,
        "summary": {
            "totalTokens": sum_tokens,
            "totalTokensDisplay": _fmt_big_num(sum_tokens),
            "totalRequests": sum_reqs,
            "totalRequestsDisplay": _fmt_big_num(sum_reqs),
            "topCategory": categories[0]["label"] if categories else "Software",
            "topCategoryShare": categories[0]["tokenSharePct"] if categories else 0,
            "modelsTracked": len(top_models),
        },
        "charts": charts,
        "topModels": top_models,
        "byLab": by_lab,
        "topApps": top_apps,
        "categories": categories,
    }

    conn.execute(
        "INSERT OR REPLACE INTO openrouter_traffic(key, payload_json, updated_at) VALUES ('latest', ?, ?)",
        (json.dumps(payload, ensure_ascii=False), ts),
    )
    conn.execute(
        "INSERT OR REPLACE INTO sync_meta(key, value, updated_at) VALUES ('traffic_synced_at', ?, ?)",
        (datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), ts),
    )
    conn.commit()
    return {"ok": True, "models": len(top_models), "apps": len(top_apps), "weeks": len((charts.get("tokens") or {}).get("dates") or [])}


def _fetch_openrouter_market_share_charts(conn: sqlite3.Connection) -> dict[str, Any]:
    """Build 52-week 100%-stacked market share series for TOKENS, EST. SPEND, and OPEN/API."""
    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}

    def _get_json(url: str) -> list[dict[str, Any]]:
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=18) as resp:
                obj = json.loads(resp.read().decode("utf-8"))
                return obj.get("data") or []
        except Exception as e:
            log.warning("Failed fetching %s: %s", url, e)
            return []

    ms_points = _get_json(OPENROUTER_MARKET_SHARE_URL)
    oc_points = _get_json(OPENROUTER_OPEN_CLOSED_URL)

    # Signature ML News palette (cohesive with warm parchment, forest emerald & deep cobalt)
    LAB_STYLE = {
        "DeepSeek":   {"color": "#2563eb"},
        "Anthropic":  {"color": "#d97745"},
        "OpenAI":     {"color": "#15803d"},
        "Meta":       {"color": "#0e7490"},
        "Google":     {"color": "#eab308"},
        "Z.ai":       {"color": "#475569"},
        "Moonshot":   {"color": "#7c3aed"},
        "Qwen":       {"color": "#9333ea"},
        "MiniMax":    {"color": "#db2777"},
        "Xiaomi":     {"color": "#f97316"},
        "xAI":        {"color": "#1e293b"},
        "NVIDIA":     {"color": "#65a30d"},
        "Tencent":    {"color": "#0284c7"},
        "Mistral":    {"color": "#dc2626"},
        "Other":      {"color": "#cbd5e1"},
    }
    RAW_KEY_MAP = {
        "deepseek": "DeepSeek",
        "anthropic": "Anthropic",
        "openai": "OpenAI",
        "google": "Google",
        "meta": "Meta",
        "z-ai": "Z.ai",
        "moonshotai": "Moonshot",
        "qwen": "Qwen",
        "x-ai": "xAI",
        "minimax": "MiniMax",
        "xiaomi": "Xiaomi",
        "nvidia": "NVIDIA",
        "tencent": "Tencent",
        "mistralai": "Mistral",
    }

    # Compute live median blended $/1M rate per provider from OpenRouter models for Spend estimate
    from statistics import median as _median
    prices_by_prov: dict[str, list[float]] = defaultdict(list)
    for r in conn.execute("SELECT provider, blended_price_1m FROM openrouter_models WHERE blended_price_1m > 0").fetchall():
        prices_by_prov[r["provider"]].append(float(r["blended_price_1m"]))
    prov_rate = {p: _median(vals) for p, vals in prices_by_prov.items() if vals}
    default_rate = prov_rate.get("Other", 0.56)

    def build_stacked(points: list[dict[str, Any]], use_spend: bool, lab_order: list[str]) -> dict[str, Any]:
        if not points:
            return {"dates": [], "series": []}
        dates = [str(p.get("x") or "")[:10] for p in points]
        allowed = set(lab_order)
        # Accumulate per-week normalized values
        week_maps: list[dict[str, float]] = []
        for p in points:
            ys = p.get("ys") or {}
            bucket: dict[str, float] = {k: 0.0 for k in lab_order}
            bucket["Other"] = 0.0
            for raw_k, raw_v in ys.items():
                val = float(raw_v or 0)
                if val <= 0:
                    continue
                prov = RAW_KEY_MAP.get(raw_k, "Other")
                if use_spend:
                    val *= prov_rate.get(prov, default_rate)
                if prov in allowed:
                    bucket[prov] += val
                else:
                    bucket["Other"] += val
            tot = sum(bucket.values()) or 1.0
            for k in bucket:
                bucket[k] = round((bucket[k] / tot) * 100.0, 2)
            week_maps.append(bucket)

        full_order = lab_order + ["Other"]
        series = []
        for lab in full_order:
            vals = [wm[lab] for wm in week_maps]
            if max(vals) < 0.4 and lab != "Other":
                continue
            series.append({
                "key": lab,
                "label": "Moonshot AI" if lab == "Moonshot" else lab,
                "color": LAB_STYLE.get(lab, {"color": "#9eaac0"})["color"],
                "values": vals,
                "latestPct": round(vals[-1], 1),
                "rateDisplay": f"${prov_rate.get(lab, default_rate):.2f}/1M" if use_spend else "",
            })
        return {"dates": dates, "series": series}

    # Pick prominent labs in clean editorial bottom-to-top stacking order (matching reference images!)
    tokens_order = ["Xiaomi", "DeepSeek", "Anthropic", "MiniMax", "Z.ai", "OpenAI", "Meta", "Moonshot", "xAI", "Google", "Qwen"]
    spend_order  = ["Anthropic", "OpenAI", "Z.ai", "Google", "Moonshot", "DeepSeek", "Meta", "Qwen", "xAI", "MiniMax", "Xiaomi"]

    tokens_chart = build_stacked(ms_points, use_spend=False, lab_order=tokens_order)
    spend_chart = build_stacked(ms_points, use_spend=True, lab_order=spend_order)

    # Open vs Proprietary 52-week chart
    oc_dates = [str(p.get("x") or "")[:10] for p in oc_points]
    open_vals, closed_vals = [], []
    for p in oc_points:
        ys = p.get("ys") or {}
        ov = float(ys.get("open") or 0)
        cv = float(ys.get("closed") or 0)
        tot = (ov + cv) or 1.0
        open_vals.append(round((ov / tot) * 100.0, 2))
        closed_vals.append(round((cv / tot) * 100.0, 2))

    open_closed_chart = {
        "dates": oc_dates,
        "series": [
            {"key": "Open-Weight", "label": "Open-Weight", "color": "#1f7a3f", "values": open_vals, "latestPct": round(open_vals[-1], 1) if open_vals else 0},
            {"key": "Proprietary", "label": "Proprietary API", "color": "#334155", "values": closed_vals, "latestPct": round(closed_vals[-1], 1) if closed_vals else 0},
        ] if oc_dates else [],
    }

    return {
        "tokens": tokens_chart,
        "spend": spend_chart,
        "openClosed": open_closed_chart,
    }


def build_frontier_series(rows: list[sqlite3.Row], range_key: str = "1y") -> dict[str, Any]:
    """Compute chronological SOTA frontier curve (overall + open-weight) from real release dates."""
    dated = [r for r in rows if r["release_date"] and len(r["release_date"]) == 10]
    dated.sort(key=lambda r: (r["release_date"], r["score"]))
    if not dated:
        # Fallback for undated datasets (e.g. ECI without dates): top scores sorted asc
        vals = [round(r["score"], 2) for r in reversed(rows[:12])]
        return {"points": [{"date": "", "score": v, "model": "", "provider": ""} for v in vals], "openPoints": [], "delta": 0.0}

    latest_date = dated[-1]["release_date"]
    try:
        end_dt = datetime.date.fromisoformat(latest_date)
    except ValueError:
        end_dt = datetime.date.today()

    days_map = {"3m": 92, "6m": 183, "1y": 366, "all": 3650}
    cutoff_dt = end_dt - datetime.timedelta(days=days_map.get(range_key, 366))
    cutoff = cutoff_dt.isoformat()

    overall_best = None
    open_best = None
    all_pts = []
    open_pts = []

    for r in dated:
        d = r["release_date"]
        sc = float(r["score"])
        if overall_best is None or sc > overall_best["score"]:
            overall_best = {"date": d, "score": round(sc, 2), "model": r["model_name"], "provider": r["provider"], "modelSlug": r["model_slug"]}
            all_pts.append(dict(overall_best))
        if r["is_open"] and (open_best is None or sc > open_best["score"]):
            open_best = {"date": d, "score": round(sc, 2), "model": r["model_name"], "provider": r["provider"], "modelSlug": r["model_slug"]}
            open_pts.append(dict(open_best))

    # Filter to range while keeping the baseline point right before cutoff
    def slice_range(pts):
        if not pts:
            return []
        before = [p for p in pts if p["date"] < cutoff]
        inside = [p for p in pts if p["date"] >= cutoff]
        res = []
        if before:
            b = dict(before[-1])
            b["date"] = cutoff
            res.append(b)
        res.extend(inside)
        if res and res[-1]["date"] < latest_date:
            tail = dict(res[-1])
            tail["date"] = latest_date
            res.append(tail)
        return res or pts[-8:]

    sliced_all = slice_range(all_pts)
    sliced_open = slice_range(open_pts)
    delta = (sliced_all[-1]["score"] - sliced_all[0]["score"]) if len(sliced_all) >= 2 else 0.0
    return {"points": sliced_all, "openPoints": sliced_open, "delta": round(delta, 2)}


def query_all_evals(conn: sqlite3.Connection, range_key: str = "1y", provider: str = "", q: str = "") -> dict[str, Any]:
    prov_filter = (provider or "").strip()
    q_low = (q or "").strip().lower()
    evals_out = []
    provider_counts: dict[str, int] = defaultdict(int)

    for spec in BENCHMARK_CATALOG:
        slug = spec["slug"]
        rows = conn.execute(
            "SELECT * FROM eval_entries WHERE eval_slug = ? ORDER BY score DESC",
            (slug,),
        ).fetchall()
        if not rows:
            continue

        for r in rows:
            provider_counts[r["provider"]] += 1

        leader = rows[0]
        open_leader = next((r for r in rows if r["is_open"]), None)
        frontier = build_frontier_series(rows, range_key)

        # Latest event for this eval
        latest_ev = conn.execute(
            "SELECT * FROM eval_events WHERE eval_slug = ? ORDER BY event_date DESC LIMIT 1",
            (slug,),
        ).fetchone()

        # Provider / model-search focused perspective: find best matching model & its exact rank!
        matched = None
        if prov_filter or q_low:
            for idx, r in enumerate(rows, start=1):
                if prov_filter and prov_filter.lower() != "all" and r["provider"].lower() != prov_filter.lower():
                    continue
                if q_low and q_low not in r["model_name"].lower() and q_low not in r["provider"].lower() and q_low not in spec["name"].lower():
                    continue
                gap = r["score"] - leader["score"]
                matched = {
                    "rank": idx,
                    "total": len(rows),
                    "modelSlug": r["model_slug"],
                    "modelName": r["model_name"],
                    "provider": r["provider"],
                    "isOpen": bool(r["is_open"]),
                    "score": round(r["score"], 2),
                    "scoreDisplay": fmt_score(r["score"], spec["unit"], spec["precision"]),
                    "gap": round(gap, 2),
                    "gapDisplay": "#1 Leader" if idx == 1 else fmt_delta(gap, spec["unit"]),
                    "releaseDate": r["release_date"],
                }
                break

        latest_date = max((r["release_date"] for r in rows if r["release_date"]), default="")
        days_since_ev = 999
        if latest_ev and latest_ev["event_date"]:
            try:
                days_since_ev = (datetime.date.today() - datetime.date.fromisoformat(latest_ev["event_date"])).days
            except ValueError:
                pass

        evals_out.append({
            "slug": slug,
            "name": spec["name"],
            "shortName": spec["short_name"],
            "category": spec["category"],
            "unit": spec["unit"],
            "precision": spec["precision"],
            "maintainer": spec["maintainer"],
            "url": spec["url"],
            "plainEnglish": spec["plain_english"],
            "modelsCount": len(rows),
            "latestDate": latest_date,
            "leader": {
                "modelSlug": leader["model_slug"],
                "modelName": leader["model_name"],
                "provider": leader["provider"],
                "isOpen": bool(leader["is_open"]),
                "score": round(leader["score"], 2),
                "scoreDisplay": fmt_score(leader["score"], spec["unit"], spec["precision"]),
                "releaseDate": leader["release_date"],
            },
            "openLeader": {
                "modelSlug": open_leader["model_slug"],
                "modelName": open_leader["model_name"],
                "provider": open_leader["provider"],
                "score": round(open_leader["score"], 2),
                "scoreDisplay": fmt_score(open_leader["score"], spec["unit"], spec["precision"]),
            } if open_leader else None,
            "sparkPoints": [p["score"] for p in frontier["points"]],
            "periodDelta": frontier["delta"],
            "periodDeltaDisplay": fmt_delta(frontier["delta"], spec["unit"]),
            "recentEvent": {
                "date": latest_ev["event_date"],
                "type": latest_ev["event_type"],
                "modelName": latest_ev["model_name"],
                "provider": latest_ev["provider"],
                "prevModelName": latest_ev["prev_model_name"],
                "deltaDisplay": fmt_delta(latest_ev["delta"], spec["unit"]),
                "summary": latest_ev["summary"],
                "daysAgo": days_since_ev,
                "isFresh": days_since_ev <= 45,
            } if latest_ev else None,
            "sortDate": (latest_ev["event_date"] if latest_ev else "") or latest_date or "",
            "matched": matched,
        })

    # Sort evals by most recent frontier change first (with latestDate tiebreaker)
    evals_out.sort(key=lambda e: (e["sortDate"], e["latestDate"], e["modelsCount"]), reverse=True)

    # Global recent moves across all evals (sorted newest first)
    recent_rows = conn.execute(
        "SELECT * FROM eval_events ORDER BY event_date DESC, abs(delta) DESC LIMIT 14"
    ).fetchall()
    recent_moves = [
        {
            "id": r["id"],
            "date": r["event_date"],
            "type": r["event_type"],
            "evalSlug": r["eval_slug"],
            "evalName": r["eval_name"],
            "modelSlug": r["model_slug"],
            "modelName": r["model_name"],
            "provider": r["provider"],
            "summary": r["summary"],
        }
        for r in recent_rows
    ]

    top_providers = [p for p, _ in sorted(provider_counts.items(), key=lambda kv: kv[1], reverse=True) if p != "Other"][:10]
    synced = conn.execute("SELECT value FROM sync_meta WHERE key = 'epoch_synced_at'").fetchone()

    return {
        "ok": True,
        "range": range_key,
        "syncedAt": synced["value"] if synced else "",
        "providers": top_providers,
        "providerMeta": PROVIDER_META,
        "recentMoves": recent_moves,
        "evals": evals_out,
    }


def query_single_eval(conn: sqlite3.Connection, slug: str, range_key: str = "1y") -> dict[str, Any]:
    spec = CATALOG_BY_SLUG.get(slug)
    if not spec:
        return {"ok": False, "error": f"Unknown eval: {slug}"}

    rows = conn.execute(
        "SELECT * FROM eval_entries WHERE eval_slug = ? ORDER BY score DESC",
        (slug,),
    ).fetchall()
    frontier = build_frontier_series(rows, range_key)

    # Map OpenRouter pricing by match_key so leaderboard shows real $/1M where matched
    or_by_key: dict[str, sqlite3.Row] = {}
    for orow in conn.execute("SELECT * FROM openrouter_models ORDER BY created_ts DESC").fetchall():
        if orow["match_key"] and orow["match_key"] not in or_by_key:
            or_by_key[orow["match_key"]] = orow

    top_score = rows[0]["score"] if rows else 0.0
    entries = []
    has_eval_cost = False
    for idx, r in enumerate(rows, start=1):
        or_match = or_by_key.get(r["match_key"])
        gap = r["score"] - top_score
        try:
            rmeta = json.loads(r["meta_json"] or "{}")
        except Exception:
            rmeta = {}
        if rmeta.get("evalCost"):
            has_eval_cost = True
        entries.append({
            "rank": idx,
            "modelSlug": r["model_slug"],
            "modelName": r["model_name"],
            "provider": r["provider"],
            "isOpen": bool(r["is_open"]),
            "effort": r["effort"],
            "score": round(r["score"], 2),
            "scoreDisplay": fmt_score(r["score"], spec["unit"], spec["precision"]),
            "gap": round(gap, 2),
            "gapDisplay": "#1" if idx == 1 else fmt_delta(gap, spec["unit"]),
            "releaseDate": r["release_date"],
            "evalCost": rmeta.get("evalCost", ""),
            "harness": rmeta.get("harness", ""),
            "reasoning": rmeta.get("reasoning", ""),
            "se": rmeta.get("se", ""),
            "ci": rmeta.get("ci", ""),
            "detail": rmeta.get("detail", ""),
            "extra": rmeta.get("extra", ""),
            "logUrl": rmeta.get("logUrl", ""),
            "runDate": rmeta.get("runDate", ""),
            "blendedPrice": round(or_match["blended_price_1m"], 2) if or_match and or_match["blended_price_1m"] > 0 else None,
            "inputPrice": round(or_match["input_price_1m"], 2) if or_match and or_match["input_price_1m"] > 0 else None,
            "outputPrice": round(or_match["output_price_1m"], 2) if or_match and or_match["output_price_1m"] > 0 else None,
            "contextDisplay": fmt_ctx(or_match["context_length"]) if or_match else None,
        })

    events = [
        {
            "date": ev["event_date"],
            "type": ev["event_type"],
            "modelSlug": ev["model_slug"],
            "modelName": ev["model_name"],
            "provider": ev["provider"],
            "prevModelName": ev["prev_model_name"],
            "scoreDisplay": fmt_score(ev["score"], spec["unit"], spec["precision"]),
            "deltaDisplay": fmt_delta(ev["delta"], spec["unit"]),
            "summary": ev["summary"],
        }
        for ev in conn.execute(
            "SELECT * FROM eval_events WHERE eval_slug = ? ORDER BY event_date DESC LIMIT 6",
            (slug,),
        ).fetchall()
    ]

    return {
        "ok": True,
        "eval": {
            "slug": spec["slug"],
            "name": spec["name"],
            "shortName": spec["short_name"],
            "category": spec["category"],
            "unit": spec["unit"],
            "precision": spec["precision"],
            "maintainer": spec["maintainer"],
            "url": spec["url"],
            "modelsCount": len(entries),
            "hasEvalCost": has_eval_cost,
            "explainer": {
                "plainEnglish": spec["plain_english"],
                "slides": spec.get("slides", []),
            },
        },
        "frontier": frontier,
        "events": events,
        "entries": entries,
        "providerMeta": PROVIDER_META,
    }


def query_model_detail(conn: sqlite3.Connection, model_slug: str) -> dict[str, Any]:
    rows = conn.execute(
        "SELECT * FROM eval_entries WHERE model_slug = ?",
        (model_slug,),
    ).fetchall()
    or_row = conn.execute(
        "SELECT * FROM openrouter_models WHERE slug = ? OR id = ? LIMIT 1",
        (model_slug, model_slug),
    ).fetchone()

    if not rows and not or_row:
        return {"ok": False, "error": f"Model not found: {model_slug}"}

    if rows:
        name = rows[0]["model_name"]
        provider = rows[0]["provider"]
        is_open = bool(rows[0]["is_open"])
        rdate = max((r["release_date"] for r in rows if r["release_date"]), default="")
        mk = rows[0]["match_key"]
        if not or_row and mk:
            or_row = conn.execute(
                "SELECT * FROM openrouter_models WHERE match_key = ? ORDER BY created_ts DESC LIMIT 1",
                (mk,),
            ).fetchone()
    else:
        name = or_row["name"]
        provider = or_row["provider"]
        is_open = bool(or_row["is_open"])
        rdate = or_row["created_date"]
        mk = or_row["match_key"]
        if mk:
            rows = conn.execute("SELECT * FROM eval_entries WHERE match_key = ?", (mk,)).fetchall()

    scores = []
    for r in rows:
        spec = CATALOG_BY_SLUG.get(r["eval_slug"])
        if not spec:
            continue
        all_eval_rows = conn.execute(
            "SELECT model_slug, score FROM eval_entries WHERE eval_slug = ? ORDER BY score DESC",
            (r["eval_slug"],),
        ).fetchall()
        rank = next((i for i, er in enumerate(all_eval_rows, 1) if er["model_slug"] == r["model_slug"]), len(all_eval_rows))
        top_score = all_eval_rows[0]["score"] if all_eval_rows else r["score"]
        pct_of_sota = round((r["score"] / top_score) * 100) if top_score > 0 else 100
        scores.append({
            "evalSlug": r["eval_slug"],
            "evalName": spec["name"],
            "category": spec["category"],
            "rank": rank,
            "total": len(all_eval_rows),
            "score": round(r["score"], 2),
            "scoreDisplay": fmt_score(r["score"], spec["unit"], spec["precision"]),
            "gapDisplay": "#1 Leader" if rank == 1 else fmt_delta(r["score"] - top_score, spec["unit"]),
            "pctOfSota": min(100, max(5, pct_of_sota)),
            "effort": r["effort"],
        })
    scores.sort(key=lambda s: (s["rank"], s["evalName"]))

    return {
        "ok": True,
        "model": {
            "slug": model_slug,
            "name": name,
            "provider": provider,
            "isOpen": is_open,
            "releaseDate": rdate or (or_row["created_date"] if or_row else ""),
            "modality": or_row["modality"] if or_row else "Text / Reasoning",
            "contextDisplay": fmt_ctx(or_row["context_length"]) if or_row else "—",
            "inputPrice": round(or_row["input_price_1m"], 2) if or_row else None,
            "outputPrice": round(or_row["output_price_1m"], 2) if or_row else None,
            "cachedPrice": round(or_row["cached_price_1m"], 2) if (or_row and or_row["cached_price_1m"] is not None) else None,
            "blendedPrice": round(or_row["blended_price_1m"], 2) if or_row else None,
            "openrouterId": or_row["id"] if or_row else "",
            "description": or_row["description"] if or_row else "",
        },
        "scores": scores,
        "providerMeta": PROVIDER_META,
    }


def query_pricing(conn: sqlite3.Connection, provider: str = "", access: str = "all", sort_by: str = "blended", q: str = "") -> dict[str, Any]:
    rows = conn.execute(
        "SELECT * FROM openrouter_models WHERE (input_price_1m > 0 OR output_price_1m > 0) ORDER BY created_ts DESC"
    ).fetchall()

    # Attach Epoch ECI composite score when matched so we can show Intelligence vs Price!
    eci_by_key: dict[str, float] = {}
    for er in conn.execute("SELECT match_key, score FROM eval_entries WHERE eval_slug = 'epoch-eci'").fetchall():
        if er["match_key"]:
            eci_by_key[er["match_key"]] = float(er["score"])

    # Compute real summary stats across all priced models
    major_rows = [r for r in rows if r["provider"] != "Other"]
    open_prices = [r["blended_price_1m"] for r in major_rows if r["is_open"] and r["blended_price_1m"] > 0]
    api_prices = [r["blended_price_1m"] for r in major_rows if not r["is_open"] and r["blended_price_1m"] > 0]
    cached_discounts = [
        round((1.0 - (r["cached_price_1m"] / r["input_price_1m"])) * 100)
        for r in major_rows
        if r["cached_price_1m"] is not None and r["input_price_1m"] > 0 and r["cached_price_1m"] < r["input_price_1m"]
    ]

    def median(xs: list[float]) -> float:
        if not xs:
            return 0.0
        s = sorted(xs)
        return s[len(s) // 2]

    prov_low = (provider or "").strip().lower()
    q_low = (q or "").strip().lower()
    items = []
    for r in rows:
        if prov_low and prov_low != "all" and r["provider"].lower() != prov_low:
            continue
        if access == "open" and not r["is_open"]:
            continue
        if access == "api" and r["is_open"]:
            continue
        if q_low and q_low not in r["name"].lower() and q_low not in r["provider"].lower() and q_low not in r["id"].lower():
            continue
        eci = eci_by_key.get(r["match_key"])
        items.append({
            "id": r["id"],
            "slug": r["slug"],
            "name": r["name"],
            "provider": r["provider"],
            "isOpen": bool(r["is_open"]),
            "modality": r["modality"],
            "contextLength": r["context_length"],
            "contextDisplay": fmt_ctx(r["context_length"]),
            "inputPrice": round(r["input_price_1m"], 3),
            "outputPrice": round(r["output_price_1m"], 3),
            "cachedPrice": round(r["cached_price_1m"], 3) if r["cached_price_1m"] is not None else None,
            "blendedPrice": round(r["blended_price_1m"], 3),
            "createdDate": r["created_date"],
            "eciScore": round(eci, 1) if eci is not None else None,
        })

    if sort_by == "newest":
        items.sort(key=lambda x: x["createdDate"], reverse=True)
    elif sort_by == "expensive":
        items.sort(key=lambda x: x["blendedPrice"], reverse=True)
    elif sort_by == "context":
        items.sort(key=lambda x: x["contextLength"], reverse=True)
    elif sort_by == "smartest":
        items.sort(key=lambda x: (x["eciScore"] is not None, x["eciScore"] or 0), reverse=True)
    else:
        items.sort(key=lambda x: x["blendedPrice"])

    synced = conn.execute("SELECT value FROM sync_meta WHERE key = 'openrouter_synced_at'").fetchone()
    return {
        "ok": True,
        "syncedAt": synced["value"] if synced else "",
        "totalPriced": len(rows),
        "summary": {
            "medianOpen": round(median(open_prices), 2),
            "medianApi": round(median(api_prices), 2),
            "medianCacheDiscount": int(median(cached_discounts)) if cached_discounts else 75,
            "openCount": len(open_prices),
            "apiCount": len(api_prices),
        },
        "models": items[:80],
        "providerMeta": PROVIDER_META,
    }


def query_releases(conn: sqlite3.Connection, provider: str = "", access: str = "all", q: str = "") -> dict[str, Any]:
    rows = conn.execute(
        "SELECT * FROM openrouter_models WHERE created_ts > 0 ORDER BY created_ts DESC LIMIT 200"
    ).fetchall()

    # Map top eval highlights per match_key
    highlights_by_key: dict[str, list[str]] = defaultdict(list)
    for spec in BENCHMARK_CATALOG:
        erows = conn.execute(
            "SELECT match_key, score FROM eval_entries WHERE eval_slug = ? ORDER BY score DESC LIMIT 5",
            (spec["slug"],),
        ).fetchall()
        for rank, er in enumerate(erows, 1):
            if er["match_key"]:
                highlights_by_key[er["match_key"]].append(f"#{rank} {spec['short_name']}")

    prov_low = (provider or "").strip().lower()
    q_low = (q or "").strip().lower()
    out = []
    for r in rows:
        if prov_low and prov_low != "all" and r["provider"].lower() != prov_low:
            continue
        if access == "open" and not r["is_open"]:
            continue
        if access == "api" and r["is_open"]:
            continue
        if q_low and q_low not in r["name"].lower() and q_low not in r["provider"].lower() and q_low not in r["id"].lower():
            continue
        try:
            tags = json.loads(r["tags_json"] or "[]")
        except Exception:
            tags = []
        out.append({
            "id": r["id"],
            "slug": r["slug"],
            "name": r["name"],
            "provider": r["provider"],
            "isOpen": bool(r["is_open"]),
            "modality": r["modality"],
            "contextDisplay": fmt_ctx(r["context_length"]),
            "inputPrice": round(r["input_price_1m"], 2),
            "outputPrice": round(r["output_price_1m"], 2),
            "blendedPrice": round(r["blended_price_1m"], 2),
            "createdDate": r["created_date"],
            "description": r["description"],
            "tags": tags,
            "evalHighlights": highlights_by_key.get(r["match_key"], [])[:3],
        })

    synced = conn.execute("SELECT value FROM sync_meta WHERE key = 'openrouter_synced_at'").fetchone()
    return {
        "ok": True,
        "syncedAt": synced["value"] if synced else "",
        "releases": out[:60],
        "providerMeta": PROVIDER_META,
    }


def query_traffic(conn: sqlite3.Connection, provider: str = "", access: str = "all", sort_by: str = "tokens", q: str = "", range_key: str = "1y") -> dict[str, Any]:
    row = conn.execute("SELECT payload_json FROM openrouter_traffic WHERE key = 'latest'").fetchone()
    if not row:
        sync_openrouter_traffic(conn)
        row = conn.execute("SELECT payload_json FROM openrouter_traffic WHERE key = 'latest'").fetchone()
    if not row:
        return {"ok": False, "error": "OpenRouter traffic data unavailable", "providerMeta": PROVIDER_META}

    data = json.loads(row["payload_json"])
    if "charts" not in data:
        sync_openrouter_traffic(conn)
        row = conn.execute("SELECT payload_json FROM openrouter_traffic WHERE key = 'latest'").fetchone()
        data = json.loads(row["payload_json"]) if row else data
    prov_low = (provider or "").strip().lower()
    q_low = (q or "").strip().lower()

    models = []
    for m in data.get("topModels") or []:
        if prov_low and prov_low != "all" and m["provider"].lower() != prov_low:
            continue
        if access == "open" and not m.get("isOpen"):
            continue
        if access == "api" and m.get("isOpen"):
            continue
        if q_low and q_low not in m["name"].lower() and q_low not in m["provider"].lower() and q_low not in m["permaslug"].lower():
            continue
        models.append(m)

    if sort_by == "growth":
        models.sort(key=lambda x: (x["changePct"] is not None, x["changePct"] if x["changePct"] is not None else -9999), reverse=True)
    elif sort_by == "requests":
        models.sort(key=lambda x: x["requests"], reverse=True)
    elif sort_by == "speed":
        models.sort(key=lambda x: (x["throughput"] is not None, x["throughput"] or 0), reverse=True)
    else:
        models.sort(key=lambda x: x["totalTokens"], reverse=True)

    # Slice 52-week stacked area charts according to top-bar timeframe (3m / 6m / 1y / all)
    weeks_keep = {"3m": 13, "6m": 26, "1y": 52, "all": 104}.get(range_key, 52)
    raw_charts = data.get("charts") or {}
    charts_out = {}
    for ck, ch in raw_charts.items():
        dates = ch.get("dates") or []
        if len(dates) > weeks_keep:
            offset = len(dates) - weeks_keep
            charts_out[ck] = {
                "dates": dates[offset:],
                "series": [
                    {**s, "values": (s.get("values") or [])[offset:]}
                    for s in (ch.get("series") or [])
                ],
            }
        else:
            charts_out[ck] = ch

    synced = conn.execute("SELECT value FROM sync_meta WHERE key = 'traffic_synced_at'").fetchone()
    return {
        "ok": True,
        "syncedAt": synced["value"] if synced else "",
        "asOfDate": data.get("asOfDate", ""),
        "range": range_key,
        "summary": data.get("summary") or {},
        "charts": charts_out,
        "topModels": models,
        "byLab": data.get("byLab") or [],
        "topApps": data.get("topApps") or [],
        "categories": data.get("categories") or [],
        "providerMeta": PROVIDER_META,
    }


def make_handler(db_path: Path):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            log.debug(fmt, *args)

        def send_json(self, payload: dict[str, Any], status: int = 200) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            if not getattr(self, "_head_only", False):
                self.wfile.write(raw)

        def do_HEAD(self) -> None:
            self._head_only = True
            try:
                self.do_GET()
            finally:
                self._head_only = False

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"
            qs = parse_qs(parsed.query)
            arg = lambda k, default="": (qs.get(k) or [default])[0]

            try:
                if path == "/ml-health":
                    with connect(db_path) as conn:
                        ec = conn.execute("SELECT COUNT(DISTINCT eval_slug) FROM eval_entries").fetchone()[0]
                        mc = conn.execute("SELECT COUNT(*) FROM openrouter_models").fetchone()[0]
                        self.send_json({"ok": True, "evals": ec, "openrouterModels": mc})
                    return

                if path == "/ml-evals":
                    with connect(db_path) as conn:
                        self.send_json(query_all_evals(conn, range_key=arg("range", "1y"), provider=arg("provider", ""), q=arg("q", "")))
                    return

                if path == "/ml-eval":
                    with connect(db_path) as conn:
                        self.send_json(query_single_eval(conn, slug=arg("slug", ""), range_key=arg("range", "1y")))
                    return

                if path == "/ml-model":
                    with connect(db_path) as conn:
                        self.send_json(query_model_detail(conn, model_slug=arg("slug", "")))
                    return

                if path == "/ml-pricing":
                    with connect(db_path) as conn:
                        self.send_json(query_pricing(
                            conn,
                            provider=arg("provider", ""),
                            access=arg("access", "all"),
                            sort_by=arg("sort", "blended"),
                            q=arg("q", ""),
                        ))
                    return

                if path == "/ml-releases":
                    with connect(db_path) as conn:
                        self.send_json(query_releases(
                            conn,
                            provider=arg("provider", ""),
                            access=arg("access", "all"),
                            q=arg("q", ""),
                        ))
                    return

                if path == "/ml-traffic":
                    with connect(db_path) as conn:
                        self.send_json(query_traffic(
                            conn,
                            provider=arg("provider", ""),
                            access=arg("access", "all"),
                            sort_by=arg("sort", "tokens"),
                            q=arg("q", ""),
                            range_key=arg("range", "1y"),
                        ))
                    return

                if path == "/analytics-summary":
                    self.send_json(ANALYTICS.summary(arg("range", "7d")))
                    return

                # Programmatic SEO, AEO (/llms.txt, /llms-full.txt), sitemap, robots, RSS, IndexNow
                import seo_pages as _seo
                with connect(db_path) as conn:
                    seo_res = _seo.dispatch_seo_request(path, conn, sys.modules[__name__])
                if seo_res is not None:
                    st, ct, body_txt = seo_res
                    raw = body_txt if isinstance(body_txt, (bytes, bytearray)) else body_txt.encode("utf-8")
                    self.send_response(st)
                    self.send_header("Content-Type", ct)
                    self.send_header("Cache-Control", "public, max-age=1800" if ct == "image/png" else "public, max-age=120")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    if not getattr(self, "_head_only", False):
                        self.wfile.write(raw)
                    return

                self.send_json({"ok": False, "error": "Not found"}, status=404)
            except Exception as e:
                log.exception("Request failed: %s", path)
                self.send_json({"ok": False, "error": str(e)}, status=500)

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length > 0 else b"{}"
            try:
                data = json.loads(body.decode("utf-8"))
            except Exception:
                data = {}
            if path == "/analytics-ingest":
                try:
                    res = ANALYTICS.record(data)
                    self.send_json(res)
                except Exception as e:
                    log.warning("Analytics record failed: %s", e)
                    self.send_json({"ok": False, "error": str(e)}, status=500)
                return
            if path == "/podcast-links":
                try:
                    items = data.get("items") if isinstance(data, dict) else (data if isinstance(data, list) else [])
                    if not isinstance(items, list):
                        self.send_json({"ok": False, "error": "invalid_payload"}, status=400)
                        return
                    import podcast_resolver as _pr
                    with connect(db_path) as conn:
                        links = _pr.resolve_batch_cached(conn, items[:60], max_live_resolves=6)
                    self.send_json({"ok": True, "links": links})
                except Exception as e:
                    log.warning("Podcast link resolve failed: %s", e)
                    self.send_json({"ok": False, "error": str(e)}, status=500)
                return
            self.send_json({"ok": False, "error": "Not found"}, status=404)

    return Handler


def background_sync_loop(db_path: Path, interval_secs: int = 6 * 3600) -> None:
    while True:
        time.sleep(interval_secs)
        try:
            with connect(db_path) as conn:
                sync_epoch_benchmarks(conn, force_download=True)
                sync_openrouter_models(conn)
                sync_openrouter_traffic(conn)
        except Exception as e:
            log.warning("Background sync failed: %s", e)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser(description="ML News loopback SQLite telemetry service.")
    ap.add_argument("--port", type=int, default=int(os.environ.get("ML_DATA_PORT", "8768")))
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--sync", action="store_true", help="Sync Epoch AI + OpenRouter into SQLite and exit")
    ap.add_argument("--force", action="store_true", help="Force re-download of Epoch AI zip")
    args = ap.parse_args()

    with connect(DB_PATH) as conn:
        need_init = conn.execute("SELECT COUNT(*) FROM eval_entries").fetchone()[0] == 0 or args.sync
        if need_init:
            r1 = sync_epoch_benchmarks(conn, force_download=args.force)
            r2 = sync_openrouter_models(conn)
            r3 = sync_openrouter_traffic(conn)
            log.info("Sync complete: epoch=%s openrouter=%s traffic=%s", r1, r2, r3)
            if args.sync:
                return

    t = threading.Thread(target=background_sync_loop, args=(DB_PATH,), daemon=True)
    t.start()
    srv = ThreadingHTTPServer((args.host, args.port), make_handler(DB_PATH))
    log.info("ML News data service listening on http://%s:%d", args.host, args.port)
    srv.serve_forever()


if __name__ == "__main__":
    main()
