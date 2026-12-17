#!/usr/bin/env python3
"""Seed the mlnews.fyi left-hand feed with live Hugging Face Daily Papers + curated ML links."""
import json
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INBOX_DIR = ROOT / "arc/news/inbox"

CURATED_STORIES = [
    {
        "title": "Epoch Capabilities Index (ECI): Tracking Frontier AI Progress Across 15+ Benchmarks",
        "url": "https://epoch.ai/benchmarks/eci",
        "source": "Epoch AI",
        "tags": ["eval", "benchmarks"],
        "explainer_url": "https://smalldocs.org/docs?cloud-document=b2c5afac-a435-4437-b159-101bf6642dfc",
    },
    {
        "title": "Measuring AI Ability to Complete Long Tasks (METR Time Horizon Methodology)",
        "url": "https://metr.org/blog/2025-03-19-measuring-ai-ability-to-complete-long-tasks/",
        "source": "METR",
        "tags": ["eval", "agents"],
    },
    {
        "title": "FrontierMath: Evaluating AI on Unpublished Research-Level Mathematics",
        "url": "https://epoch.ai/frontiermath",
        "source": "Epoch AI",
        "tags": ["eval", "math"],
    },
    {
        "title": "ARC Prize & ARC-AGI-2: Why Fluid Reasoning Defeats Pretraining Memorization",
        "url": "https://arcprize.org/",
        "source": "ARC Prize",
        "tags": ["eval", "reasoning"],
    },
    {
        "title": "Vending-Bench: Testing Long-Horizon Agent Coherence Over 365 Simulated Business Days",
        "url": "https://andonlabs.com/evals/vending-bench",
        "source": "Andon Labs",
        "tags": ["eval", "agents"],
    },
    {
        "title": "OpenRouter Live Model Catalog & Token Pricing Telemetry",
        "url": "https://openrouter.ai/rankings",
        "source": "OpenRouter",
        "tags": ["release", "inference"],
    },
    {
        "title": "SWE-bench Verified: Benchmarking Real-World Autonomous Software Engineering",
        "url": "https://www.swebench.com/",
        "source": "SWE-bench",
        "tags": ["eval", "coding"],
    },
    {
        "title": "Terminal-Bench: Evaluating Autonomous Agents Inside Real Docker Shells",
        "url": "https://www.tbench.ai/",
        "source": "Stanford / Laude",
        "tags": ["eval", "systems"],
    },
]


def fetch_hf_daily_papers(limit: int = 14) -> list[dict]:
    req = urllib.request.Request(
        f"https://huggingface.co/api/daily_papers?limit={limit}",
        headers={"User-Agent": "mlnews-fyi/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            items = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"HF Daily Papers fetch skipped: {e}")
        return []

    out = []
    for entry in items:
        paper = entry.get("paper") or {}
        pid = (paper.get("id") or "").strip()
        title = (paper.get("title") or entry.get("title") or "").strip().replace("\n", " ")
        title = " ".join(title.split())
        if not pid or not title:
            continue
        org = ""
        if paper.get("organization") and isinstance(paper["organization"], dict):
            org = (paper["organization"].get("fullname") or paper["organization"].get("name") or "").strip()
        tags = ["paper"]
        low = title.lower()
        if any(k in low for k in ("agent", "tool", "gui", "browser")):
            tags.append("agents")
        elif any(k in low for k in ("code", "swe", "program", "debug")):
            tags.append("coding")
        elif any(k in low for k in ("video", "vision", "image", "3d", "multimodal")):
            tags.append("multimodal")
        elif any(k in low for k in ("kernel", "quant", "kv", "inference", "attention", "moe", "flash")):
            tags.append("systems")
        elif any(k in low for k in ("reason", "rl", "math", "think")):
            tags.append("reasoning")
        out.append({
            "title": title,
            "url": f"https://arxiv.org/abs/{pid}",
            "source": org or "arXiv / HF Papers",
            "tags": tags,
        })
    return out


def main() -> None:
    INBOX_DIR.mkdir(parents=True, exist_ok=True)
    papers = fetch_hf_daily_papers(14)
    stories = papers + CURATED_STORIES
    payload = {"publishNow": len(stories), "articles": stories}
    out_file = INBOX_DIR / f"seed-{int(time.time())}.json"
    out_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Queued {len(stories)} ML stories ({len(papers)} live HF Daily Papers + {len(CURATED_STORIES)} curated) -> {out_file}")


if __name__ == "__main__":
    main()
