#!/usr/bin/env python3
"""Bold light-mode 1200x630 PNG OpenGraph social card renderer for ML News (mlnews.fyi).

Rendered at 2x supersampling (2400x1260 -> 1200x630 LANCZOS) for razor-sharp
neural-net brand logo, curves, and typography on X, LinkedIn, Slack, and iMessage.
Uses O(log n) binary-search truncation (guaranteed terminating) + 20-min LRU cache.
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

S = 2
W, H = 1200 * S, 630 * S
OUT_W, OUT_H = 1200, 630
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
    px = size * S
    key = (bold, px)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    paths = _BOLD_PATHS if bold else _REG_PATHS
    for p in paths:
        if os.path.exists(p):
            try:
                f = ImageFont.truetype(p, px)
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
        return len(text) * 10 * S


def _truncate(draw, text: str, font, max_w: int) -> str:
    s = (text or "").strip()
    if not s or max_w <= 24 * S:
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
    out = img.resize((OUT_W, OUT_H), Image.LANCZOS)
    buf = io.BytesIO()
    out.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def _draw_ml_logo(draw, x: int, y: int, size: int) -> None:
    """Draw ML News exact 2-3-2 geometric neural network logo on navy rounded square."""
    rx = int(size * 0.24)
    draw.rounded_rectangle((x, y, x + size, y + size), radius=rx, fill=(23, 32, 56))
    u = size / 32.0
    left = [(x + int(8 * u), y + int(11 * u)), (x + int(8 * u), y + int(21 * u))]
    mid = [(x + int(16 * u), y + int(7.5 * u)), (x + int(16 * u), y + int(16 * u)), (x + int(16 * u), y + int(24.5 * u))]
    right = [(x + int(24 * u), y + int(11 * u)), (x + int(24 * u), y + int(21 * u))]

    lw = max(3, int(1.65 * u))
    for a in left:
        for b in mid:
            draw.line((a, b), fill=(86, 178, 224), width=lw)
    for b in mid:
        for c in right:
            draw.line((b, c), fill=(52, 211, 153), width=lw)

    def dot(pt, r_units, color):
        r = max(4, int(r_units * u))
        draw.ellipse((pt[0] - r, pt[1] - r, pt[0] + r, pt[1] + r), fill=color)

    for p in left:
        dot(p, 2.7, (96, 165, 250))
    dot(mid[0], 2.5, (255, 255, 255))
    dot(mid[1], 3.1, (52, 211, 153))
    dot(mid[2], 2.5, (255, 255, 255))
    for p in right:
        dot(p, 2.7, (52, 211, 153))


def _light_frame(badge: str, footer_right: str = "mlnews.fyi", *, is_hero: bool = False):
    cream = (246, 246, 239)
    white = (255, 255, 255)
    border = (224, 219, 206)
    brand = (15, 118, 110)  # Deep crisp teal-emerald matching ML News
    pill_bg = (236, 253, 245)
    pill_border = (167, 243, 208)

    img = Image.new("RGB", (W, H), cream)
    draw = ImageDraw.Draw(img)

    pad = 26 * S
    draw.rounded_rectangle((pad, pad, W - pad, H - pad), radius=26 * S, fill=white, outline=border, width=2 * S)
    draw.rounded_rectangle((pad, pad, W - pad, pad + 26 * S), radius=26 * S, fill=brand)
    draw.rectangle((pad, pad + 14 * S, W - pad, pad + 32 * S), fill=white)

    if badge:
        bf = _font(19 if is_hero else 17, bold=True)
        btxt = _truncate(draw, badge.upper(), bf, 400 * S)
        bw = _text_w(draw, btxt, bf)
        bx1 = W - 64 * S
        bx0 = bx1 - bw - 36 * S
        by0 = (74 if is_hero else 66) * S
        by1 = by0 + (44 if is_hero else 38) * S
        draw.rounded_rectangle((bx0, by0, bx1, by1), radius=22 * S, fill=pill_bg, outline=pill_border, width=2 * S)
        draw.text((bx0 + 18 * S, by0 + (10 if is_hero else 8) * S), btxt, font=bf, fill=brand)

    fy = H - 96 * S
    draw.line((64 * S, fy, W - 64 * S, fy), fill=(235, 231, 222), width=2 * S)
    draw.text((64 * S, fy + 16 * S), footer_right, font=_font(26, bold=True), fill=brand)
    rf = _font(21, bold=False)
    rtxt = "Free · Updated daily · Papers, visual explainers & evals"
    rw = _text_w(draw, rtxt, rf)
    draw.text((W - 64 * S - rw, fy + 20 * S), rtxt, font=rf, fill=(104, 100, 90))

    return img, draw


def _base_subpage(
    badge: str,
    title: str,
    subtitle: str,
    stats: list[tuple[str, str]],
    highlights: list[str],
    footer_right: str = "mlnews.fyi",
) -> bytes:
    img, draw = _light_frame(badge, footer_right=footer_right, is_hero=False)
    ink = (20, 20, 19)
    brand = (15, 118, 110)
    muted = (84, 80, 72)

    _draw_ml_logo(draw, 64 * S, 60 * S, 54 * S)
    draw.text((132 * S, 68 * S), "ML News", font=_font(32, bold=True), fill=ink)

    tf = _font(52 if len(title) <= 34 else 42, bold=True)
    y = 136 * S
    for ln in _wrap(draw, title, tf, W - 128 * S, max_lines=2):
        draw.text((64 * S, y), ln, font=tf, fill=ink)
        y += (60 if len(title) <= 34 else 50) * S

    if subtitle:
        sf = _font(23, bold=False)
        for ln in _wrap(draw, subtitle, sf, W - 128 * S, max_lines=2):
            draw.text((64 * S, y + 6 * S), ln, font=sf, fill=muted)
            y += 32 * S

    stat_y = max(y + 18 * S, 294 * S)
    if stats:
        n = min(len(stats), 4)
        gap = 18 * S
        box_w = (W - 128 * S - gap * (n - 1)) // n
        for i, (lbl, val) in enumerate(stats[:n]):
            x0 = 64 * S + i * (box_w + gap)
            x1 = x0 + box_w
            bg = (236, 253, 245) if i == 0 else (248, 247, 242)
            bd = (167, 243, 208) if i == 0 else (228, 223, 212)
            draw.rounded_rectangle((x0, stat_y, x1, stat_y + 104 * S), radius=15 * S, fill=bg, outline=bd, width=2 * S)
            draw.text((x0 + 20 * S, stat_y + 16 * S), _truncate(draw, lbl.upper(), _font(15, bold=True), box_w - 40 * S), font=_font(15, bold=True), fill=(104, 100, 90))
            draw.text((x0 + 20 * S, stat_y + 44 * S), _truncate(draw, str(val), _font(30, bold=True), box_w - 40 * S), font=_font(30, bold=True), fill=brand if i == 0 else ink)
        stat_y += 120 * S

    if highlights:
        hf = _font(21, bold=False)
        hy = min(stat_y + 2 * S, 434 * S)
        for item in highlights[:3]:
            if hy > 500 * S:
                break
            draw.ellipse((68 * S, hy + 8 * S, 78 * S, hy + 18 * S), fill=brand)
            draw.text((90 * S, hy), _truncate(draw, item, hf, W - 160 * S), font=hf, fill=(44, 48, 56))
            hy += 31 * S

    return _to_png(img)


def render_default_card(eval_count: int, model_count: int, explainer_count: int, top_lab: str = "") -> Optional[bytes]:
    key = f"ml:default:v2:{eval_count}:{model_count}:{explainer_count}"

    def _build() -> bytes:
        img, draw = _light_frame("Updated Daily", footer_right="mlnews.fyi", is_hero=True)
        ink = (20, 20, 19)
        brand = (15, 118, 110)

        # HUGE logo + HUGE wordmark
        _draw_ml_logo(draw, 64 * S, 68 * S, 114 * S)
        draw.text((202 * S, 80 * S), "ML News", font=_font(82, bold=True), fill=ink)

        # Big bold 2-line explainer
        explainer = "Daily updates on ML papers with visual explainers, opinions, podcasts & live evals."
        ef = _font(41, bold=True)
        ey = 216 * S
        for ln in _wrap(draw, explainer, ef, W - 128 * S, max_lines=2):
            draw.text((64 * S, ey), ln, font=ef, fill=(38, 42, 54))
            ey += 56 * S

        # 3 chunky high-contrast live cards
        cards = [
            ("Visual Paper Decks", f"{explainer_count} Explainers"),
            ("Live Frontier Evals", f"{eval_count} Benchmarks"),
            ("Evaluated Models", f"{model_count} Models"),
        ]
        gap = 22 * S
        tile_w = (W - 128 * S - gap * 2) // 3
        ty0, ty1 = 368 * S, 502 * S
        for i, (lbl, val) in enumerate(cards):
            x0 = 64 * S + i * (tile_w + gap)
            x1 = x0 + tile_w
            bg = (236, 253, 245) if i == 0 else (248, 247, 242)
            bd = (167, 243, 208) if i == 0 else (228, 223, 212)
            draw.rounded_rectangle((x0, ty0, x1, ty1), radius=18 * S, fill=bg, outline=bd, width=2 * S)
            draw.text((x0 + 24 * S, ty0 + 20 * S), _truncate(draw, lbl.upper(), _font(17, bold=True), tile_w - 48 * S), font=_font(17, bold=True), fill=(104, 100, 90))
            draw.text((x0 + 24 * S, ty0 + 54 * S), _truncate(draw, val, _font(38, bold=True), tile_w - 48 * S), font=_font(38, bold=True), fill=brand if i == 0 else ink)

        return _to_png(img)

    return _cached(key, _build)


def render_this_week_card(
    week_label: str,
    paper_count: int,
    explainer_count: int,
    opinion_count: int,
    top_models: list[str],
) -> Optional[bytes]:
    key = f"ml:week:v2:{week_label}:{paper_count}:{explainer_count}:{opinion_count}:{','.join(top_models[:2])}"
    return _cached(key, lambda: _base_subpage(
        badge="WEEKLY ML BRIEF",
        title=f"This Week in ML ({week_label})",
        subtitle="Top new arXiv papers with 5-slide visual explainers, broad-ML researcher opinions, and live frontier eval leaders.",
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
    key = f"ml:explainers:v2:{explainer_count}:{len(sample_titles)}"
    return _cached(key, lambda: _base_subpage(
        badge="SMALLDOCS VISUAL DECKS",
        title="Visual ML Paper Explainers",
        subtitle="Complex arXiv machine learning papers distilled into crisp, interactive 5-slide visual explainers — free to browse.",
        stats=[
            ("Public Decks", str(explainer_count)),
            ("Format", "5-Slide Visual"),
            ("Coverage", "100% Papers"),
            ("Cost", "Free"),
        ],
        highlights=sample_titles[:3],
        footer_right="mlnews.fyi/explainers",
    ))



def render_podcasts_card(episode_count: int, show_count: int, sample_titles: list[str]) -> Optional[bytes]:
    key = f"ml:podcasts:v2:{episode_count}:{len(sample_titles)}"
    return _cached(key, lambda: _base_subpage(
        badge="CURATED ML PODCASTS",
        title="ML & AI Podcasts Directory",
        subtitle="Daily curated ML researcher interviews & systems engineering podcasts — 1-tap Spotify & Apple Podcasts + RSS.",
        stats=[
            ("Episodes", str(episode_count)),
            ("Listen On", "Spotify · Apple"),
            ("Tracked Shows", f"{show_count} Shows"),
            ("RSS Feed", "/rss/podcasts"),
        ],
        highlights=sample_titles[:3],
        footer_right="mlnews.fyi/podcasts",
    ))


def render_year_2027_card(eval_count: int, model_count: int, explainer_count: int, top_lab: str, highlights: list[str]) -> Optional[bytes]:
    key = f"ml:2027:v1:{eval_count}:{model_count}:{explainer_count}:{top_lab}"
    return _cached(key, lambda: _base_subpage(
        badge="2027 AI & ML HUB",
        title="2027 in Machine Learning & AI",
        subtitle="Frontier and open-weights leaders across 20 Epoch AI benchmarks, OpenRouter traffic, and ground-up paper concept explainers.",
        stats=[
            ("Benchmarks", str(eval_count)),
            ("Tracked Models", str(model_count)),
            ("Explainers", str(explainer_count)),
            ("Top Lab", top_lab or "Frontier"),
        ],
        highlights=highlights[:3],
        footer_right="mlnews.fyi/2027",
    ))


def render_year_review_card(eval_count: int, model_count: int, explainer_count: int, top_lab: str, highlights: list[str]) -> Optional[bytes]:
    key = f"ml:2026:v1:{eval_count}:{model_count}:{explainer_count}:{top_lab}"
    return _cached(key, lambda: _base_subpage(
        badge="2026 YEAR IN REVIEW",
        title="2026 in Machine Learning & AI",
        subtitle="Frontier eval leaders across 20 Epoch AI benchmarks, open-weights progress, OpenRouter traffic & visual paper explainers.",
        stats=[
            ("Benchmarks", str(eval_count)),
            ("Tracked Models", str(model_count)),
            ("Visual Explainers", str(explainer_count)),
            ("Top Lab", top_lab or "Frontier"),
        ],
        highlights=highlights[:3],
        footer_right="mlnews.fyi/2026",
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
    key = f"ml:eval:v2:{short_name}:{leader_name}:{leader_score}:{open_name}:{model_count}"
    return _cached(key, lambda: _base_subpage(
        badge=f"BENCHMARK · {category}",
        title=f"{short_name} Leaderboard",
        subtitle=f"Live frontier model rankings, open-weights leaders, and historical score progression across {model_count} models.",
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
    key = f"ml:model:v2:{name}:{wins}:{eval_count}:{price_in}:{price_out}"
    return _cached(key, lambda: _base_subpage(
        badge=f"{provider} · {'OPEN WEIGHTS' if is_open else 'API MODEL'}",
        title=f"{name} Scorecard",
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
    key = f"ml:lab:v2:{provider}:{wins}:{model_count}"
    return _cached(key, lambda: _base_subpage(
        badge="AI RESEARCH LAB",
        title=f"{provider} — Benchmarks & Pricing",
        subtitle=f"Track all evaluated {provider} models, benchmark standings, open-weights releases, and live API token costs.",
        stats=[
            ("#1 Wins", str(wins)),
            ("Models", str(model_count)),
            ("Live Pricing", "OpenRouter"),
            ("Data Source", "Epoch AI"),
        ],
        highlights=top_models[:3],
        footer_right="mlnews.fyi/labs",
    ))
