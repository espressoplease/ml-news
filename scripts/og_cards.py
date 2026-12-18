#!/usr/bin/env python3
"""Dynamic 1200x630 PNG OpenGraph social card renderer for ML News (mlnews.fyi).

Uses Pillow (PIL) with system TrueType fonts and a thread-safe 20-minute TTL
in-memory LRU cache. Uses guaranteed-terminating binary-search text truncation.
"""

from __future__ import annotations

import io
import os
import threading
import time
from collections import OrderedDict
from typing import Any, Optional

try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PIL = True
except Exception:
    HAS_PIL = False

W, H = 1200, 630
CACHE_TTL = 1200.0
CACHE_MAX = 128

_CACHE_LOCK = threading.Lock()
_CACHE: "OrderedDict[str, tuple[float, bytes]]" = OrderedDict()

_BOLD_PATHS = [
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]
_REG_PATHS = [
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]
_FONT_CACHE: dict[tuple[bool, int], Any] = {}


def _font(size: int, bold: bool = False):
    key = (bold, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    paths = _BOLD_PATHS if bold else _REG_PATHS
    for p in paths:
        if os.path.exists(p):
            try:
                f = ImageFont.truetype(p, size)
                _FONT_CACHE[key] = f
                return f
            except Exception:
                continue
    f = ImageFont.load_default()
    _FONT_CACHE[key] = f
    return f


def _text_w(draw, text: str, font) -> int:
    try:
        box = draw.textbbox((0, 0), text, font=font)
        return int(box[2] - box[0])
    except Exception:
        return len(text) * 10


def _truncate(draw, text: str, font, max_w: int) -> str:
    """Truncate text with '...' to fit max_w using O(log n) binary search."""
    s = (text or "").strip()
    if not s or max_w <= 20:
        return ""
    if _text_w(draw, s, font) <= max_w:
        return s
    ell = "..."
    lo, hi = 0, len(s)
    best = ""
    while lo <= hi:
        mid = (lo + hi) // 2
        cand = s[:mid].rstrip() + ell
        if _text_w(draw, cand, font) <= max_w:
            best = cand
            lo = mid + 1
        else:
            hi = mid - 1
    return best or ell


def _wrap(draw, text: str, font, max_w: int, max_lines: int = 2) -> list[str]:
    words = (text or "").split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if _text_w(draw, cand, font) <= max_w:
            cur = cand
        else:
            if cur:
                lines.append(cur)
                if len(lines) >= max_lines:
                    lines[-1] = _truncate(draw, lines[-1] + " " + w, font, max_w)
                    return lines
            cur = w
    if cur and len(lines) < max_lines:
        lines.append(_truncate(draw, cur, font, max_w))
    return lines


def _cached(key: str, builder) -> Optional[bytes]:
    if not HAS_PIL:
        return None
    now = time.time()
    with _CACHE_LOCK:
        hit = _CACHE.get(key)
        if hit and now - hit[0] < CACHE_TTL:
            _CACHE.move_to_end(key)
            return hit[1]
    data = builder()
    if data:
        with _CACHE_LOCK:
            _CACHE[key] = (now, data)
            _CACHE.move_to_end(key)
            while len(_CACHE) > CACHE_MAX:
                _CACHE.popitem(last=False)
    return data


def _to_png(img: "Image.Image") -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def _base_canvas(
    badge: str,
    title: str,
    subtitle: str,
    stats: list[tuple[str, str]],
    highlights: list[str],
    footer_right: str = "mlnews.fyi",
    accent: tuple[int, int, int] = (16, 185, 129),
) -> bytes:
    bg = (15, 23, 38)
    panel = (23, 34, 54)
    border = (42, 58, 86)
    ink = (244, 247, 252)
    muted = (156, 173, 198)

    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)

    # Top accent bar + subtle decorative grid lines
    d.rectangle([(0, 0), (W, 8)], fill=accent)
    for gx in range(880, W, 64):
        d.line([(gx, 8), (gx, 240)], fill=(26, 38, 60), width=1)
    for gy in range(60, 240, 60):
        d.line([(880, gy), (W, gy)], fill=(26, 38, 60), width=1)

    # Brand badge top-left
    d.rounded_rectangle([(60, 44), (104, 88)], radius=10, fill=(24, 38, 62), outline=accent, width=2)
    d.ellipse([(68, 56), (76, 64)], fill=(110, 231, 183))
    d.ellipse([(68, 72), (76, 80)], fill=(110, 231, 183))
    d.ellipse([(88, 64), (96, 72)], fill=accent)
    d.line([(76, 60), (88, 68)], fill=(52, 211, 153), width=2)
    d.line([(76, 76), (88, 68)], fill=(52, 211, 153), width=2)

    d.text((118, 50), "ML News", font=_font(28, bold=True), fill=ink)

    # Pill badge top-right
    f_badge = _font(19, bold=True)
    badge_txt = _truncate(d, badge.upper(), f_badge, 360)
    bw = _text_w(d, badge_txt, f_badge)
    d.rounded_rectangle([(W - 60 - bw - 32, 46), (W - 60, 84)], radius=18, fill=(20, 62, 56), outline=accent, width=1)
    d.text((W - 60 - bw - 16, 54), badge_txt, font=f_badge, fill=(167, 243, 208))

    # Main title
    f_title = _font(48 if len(title) < 38 else 40, bold=True)
    t_lines = _wrap(d, title, f_title, W - 120, max_lines=2)
    y = 122
    for ln in t_lines:
        d.text((60, y), ln, font=f_title, fill=ink)
        y += 56 if len(title) < 38 else 48

    # Subtitle
    if subtitle:
        f_sub = _font(23, bold=False)
        s_lines = _wrap(d, subtitle, f_sub, W - 120, max_lines=2)
        y += 6
        for ln in s_lines:
            d.text((60, y), ln, font=f_sub, fill=muted)
            y += 32

    # Stat boxes row
    stat_y = max(y + 20, 295)
    if stats:
        n = min(len(stats), 4)
        gap = 18
        box_w = (W - 120 - gap * (n - 1)) // n
        f_lbl = _font(16, bold=True)
        f_val = _font(30, bold=True)
        for i, (lbl, val) in enumerate(stats[:n]):
            x0 = 60 + i * (box_w + gap)
            x1 = x0 + box_w
            d.rounded_rectangle([(x0, stat_y), (x1, stat_y + 106)], radius=14, fill=panel, outline=border, width=1)
            d.text((x0 + 20, stat_y + 16), _truncate(d, lbl.upper(), f_lbl, box_w - 40), font=f_lbl, fill=muted)
            d.text((x0 + 20, stat_y + 46), _truncate(d, str(val), f_val, box_w - 40), font=f_val, fill=ink)
        stat_y += 126

    # Highlights list
    if highlights:
        f_hi = _font(20, bold=False)
        hy = min(stat_y + 4, 452)
        for item in highlights[:3]:
            if hy > 540:
                break
            d.ellipse([(64, hy + 8), (72, hy + 16)], fill=accent)
            d.text((84, hy), _truncate(d, item, f_hi, W - 150), font=f_hi, fill=(220, 232, 248))
            hy += 32

    # Footer
    d.line([(60, H - 64), (W - 60, H - 64)], fill=border, width=1)
    d.text((60, H - 46), "Daily ML papers, visual SmallDocs explainers, broad-ML opinions & live evals", font=_font(18, bold=False), fill=muted)
    f_fr = _font(19, bold=True)
    fr_txt = _truncate(d, footer_right, f_fr, 280)
    fw = _text_w(d, fr_txt, f_fr)
    d.text((W - 60 - fw, H - 47), fr_txt, font=f_fr, fill=(110, 231, 183))

    return _to_png(img)


def render_default_card(eval_count: int, model_count: int, explainer_count: int, top_lab: str = "") -> Optional[bytes]:
    key = f"default:{eval_count}:{model_count}:{explainer_count}:{top_lab}"
    return _cached(key, lambda: _base_canvas(
        badge="LIVE ML INTELLIGENCE",
        title="Daily ML Papers, Visual Explainers & Live Evals",
        subtitle="Curated broad-ML research, 5-slide SmallDocs paper decks, researcher opinions, podcasts, and frontier benchmark scorecards.",
        stats=[
            ("Visual Explainers", str(explainer_count)),
            ("Live Benchmarks", str(eval_count)),
            ("Evaluated Models", str(model_count)),
            ("Top Traffic Lab", top_lab or "Live"),
        ],
        highlights=[
            "Every new ML paper paired with a free 5-slide visual SmallDocs explainer",
            "Broad ML coverage: robotics, RL, vision, statistical theory, bio-ML & systems",
        ],
        footer_right="mlnews.fyi",
    ))


def render_this_week_card(
    week_label: str,
    paper_count: int,
    explainer_count: int,
    opinion_count: int,
    top_models: list[str],
) -> Optional[bytes]:
    key = f"week:{week_label}:{paper_count}:{explainer_count}:{opinion_count}:{','.join(top_models[:2])}"
    return _cached(key, lambda: _base_canvas(
        badge="WEEKLY ML BRIEF",
        title=f"This Week in Machine Learning ({week_label})",
        subtitle="Top new papers with 5-slide visual explainers, broad-ML researcher essays, OpenRouter traffic leaders, and frontier eval standings.",
        stats=[
            ("Visual Explainers", str(explainer_count)),
            ("Curated Papers", str(paper_count)),
            ("ML Opinions", str(opinion_count)),
            ("Updated", "Daily"),
        ],
        highlights=top_models[:3] or ["Live Epoch AI evals, OpenRouter token share & API pricing"],
        footer_right="mlnews.fyi/this-week",
    ))


def render_explainers_card(explainer_count: int, sample_titles: list[str]) -> Optional[bytes]:
    key = f"explainers:{explainer_count}:{len(sample_titles)}"
    return _cached(key, lambda: _base_canvas(
        badge="SMALLDOCS VISUAL DECKS",
        title="Visual ML Paper Explainers Library",
        subtitle="Complex arXiv machine learning papers distilled into crisp, interactive 5-slide visual SmallDocs explainers — free to browse.",
        stats=[
            ("Public Decks", str(explainer_count)),
            ("Format", "5-Slide Visual"),
            ("Coverage", "100% Papers"),
            ("Cost", "Free"),
        ],
        highlights=sample_titles[:3],
        footer_right="mlnews.fyi/explainers",
    ))


def render_eval_card(
    short_name: str,
    category: str,
    leader_name: str,
    leader_score: str,
    open_name: str,
    open_score: str,
    model_count: int,
    top_rows: list[str],
) -> Optional[bytes]:
    key = f"eval:{short_name}:{leader_name}:{leader_score}:{open_name}:{model_count}"
    return _cached(key, lambda: _base_canvas(
        badge=f"BENCHMARK · {category}",
        title=f"{short_name} Leaderboard",
        subtitle=f"Live frontier model rankings, open-weights leaders, and historical score progression across {model_count} evaluated models.",
        stats=[
            ("#1 Overall", leader_name or "—"),
            ("Top Score", leader_score or "—"),
            ("#1 Open Weights", f"{open_name} ({open_score})" if open_name else "—"),
            ("Models Ranked", str(model_count)),
        ],
        highlights=top_rows[:3],
        footer_right="mlnews.fyi/evals",
    ))


def render_model_card(
    name: str,
    provider: str,
    is_open: bool,
    wins: int,
    eval_count: int,
    price_in: str,
    price_out: str,
    top_scores: list[str],
) -> Optional[bytes]:
    key = f"model:{name}:{wins}:{eval_count}:{price_in}:{price_out}"
    return _cached(key, lambda: _base_canvas(
        badge=f"{provider} · {'OPEN WEIGHTS' if is_open else 'API MODEL'}",
        title=f"{name} Benchmark Scorecard",
        subtitle=f"Cross-benchmark Epoch AI rankings, #1 leaderboard wins, and live OpenRouter API token pricing for {name}.",
        stats=[
            ("#1 Wins", str(wins)),
            ("Evals Ranked", str(eval_count)),
            ("Input / 1M", price_in or "—"),
            ("Output / 1M", price_out or "—"),
        ],
        highlights=top_scores[:3],
        footer_right="mlnews.fyi/models",
    ))


def render_lab_card(
    provider: str,
    wins: int,
    model_count: int,
    top_models: list[str],
) -> Optional[bytes]:
    key = f"lab:{provider}:{wins}:{model_count}"
    return _cached(key, lambda: _base_canvas(
        badge="AI RESEARCH LAB",
        title=f"{provider} — Frontier Benchmarks & Pricing",
        subtitle=f"Track all evaluated {provider} models, benchmark standings, open-weights releases, and live API token costs.",
        stats=[
            ("#1 Benchmark Wins", str(wins)),
            ("Evaluated Models", str(model_count)),
            ("Live Pricing", "OpenRouter"),
            ("Data Source", "Epoch AI"),
        ],
        highlights=top_models[:3],
        footer_right="mlnews.fyi/labs",
    ))
