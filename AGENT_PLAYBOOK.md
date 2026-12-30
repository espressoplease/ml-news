# ML News (`mlnews.fyi`) — Daily Research & Editorial Quality Playbook

Content **quality** is the #1 differentiator for `mlnews.fyi`. This playbook adapts the battle-tested production research architecture from `tradernews.fyi` and `venturenews.fyi` — combining a **signal-first pre-brief**, **6 parallel `flash` research desks** spanning the full breadth of ML (not just LLMs), **code-enforced URL & editorial integrity gates**, **visual SmallDocs paper explainers**, and **dripped publishing**.

---

## Step 1: Signal-First Pre-Brief (Before ANY Web Search)

Never let research agents search blind. Always run the live pre-brief first:

```bash
cd /Users/mac/code/ml-news
python3 scripts/agent_ingest.py research-brief --days 7
```

This single command:
1. Syncs live **Epoch AI benchmarks** (20 evals + `#1` takeover history), **OpenRouter live pricing/releases**, and **OpenRouter 52-week traffic**.
2. Pulls live published stories from `/articles.json` + local backlog and builds a **strict exclusion list** (`coveredUrlCount`, `coveredArxivIds`, `recentTitles`).
3. Computes **24-hour category coverage vs. daily targets** so desks fill genuine gaps instead of over-indexing on one type of story.
4. Surfaces live **eval takeovers**, **OpenRouter traffic surges (`+15%+` WoW or new)**, **recent releases**, **fresh Hugging Face Daily Papers**, **fresh ML opinion essays (`freshOpinions`)**, **fresh ML podcast episodes**, and **fresh ML education guides**.

---

## Step 2: 6 Parallel Sharded `flash` Desks (NEVER `flash_lite`)

Spawn **6 parallel `flash` subagents** (passing each desk the relevant slice of the pre-brief + the full exclusion list). Splitting by beat keeps the feed balanced across **all of machine learning** (robotics, RL, vision, world models, theory, scientific ML, systems, and LLMs — never an LLM-only echo chamber).

| Desk | Beat | Daily Target | Primary Free, High-Signal Sources |
|---|---|---|---|
| **Desk A** | **High-Signal Papers + SmallDocs Explainers** | `3–4` (`paper`) — **every paper gets a visual explainer** | Hugging Face Daily Papers, arXiv (`cs.LG`, `cs.RO`, `cs.CV`, `stat.ML`, `q-bio.QM`, `cs.CL`), lab technical reports — **must** have real evals, released weights/code, or a genuinely memorable mechanism across broad ML (not just LLMs!) |
| **Desk B** | **ML Opinions & Researcher Essays (Broad ML, NOT just LLMs)** | `2–3` (`opinion`) | Ben Recht (*arg min*), Rodney Brooks, Ken Goldberg / BAIR Blog, Arvind Narayanan & Sayash Kapoor (*AI Snake Oil / Normal Tech*), Nathan Lambert (*Interconnects*), Eugene Yan, Tim Dettmers, *The Gradient*, Chip Huyen, Richard Sutton, François Chollet, Chelsea Finn, Chris Olah — essays on robotics, RL, ML theory/statistics, hardware, vision/world models, scientific ML, eval culture, and field critiques |
| **Desk C** | **ML Systems, Inference & Open-Source Infra** | `2–3` (`systems`) | vLLM, SGLang, PyTorch, JAX, Hugging Face, Triton/CUDA/FlashAttention blogs, Modal, Cloudflare, Together/Fireworks engineering posts, real incident postmortems & kernel benchmarks |
| **Desk D** | **ML Education (Articles + Videos)** | `2–3` (`education`, +`video` for YouTube) | Sebastian Raschka (*Ahead of AI*), Lilian Weng (*Lil'Log*), Andrej Karpathy, 3Blue1Brown, Jay Alammar, Anthropic *Transformer Circuits*, Stanford CS336/CS229, Welch Labs, Distill |
| **Desk E** | **ML Podcasts** | `1–2` (`podcast`) | Dwarkesh Podcast, Latent Space, Machine Learning Street Talk, No Priors, Gradient Dissent, Lex Fridman (researcher interviews across robotics, neuroscience, RL, science, and LLMs) — auto-gets `Listen: [Spotify] [Apple Podcasts]` pills |
| **Desk F** | **Frontier Models, Evals & Traffic** | `2–3` (`eval`, `release`) | Epoch AI, OpenRouter rankings, OpenAI/Anthropic/Google DeepMind/DeepSeek/Qwen/xAI/Meta/Mistral primary blogs & model cards, Artificial Analysis, METR, ARC Prize |

---

## Step 3: Strict Editorial Quality Rubric (Enforced in Prompt AND Code)

Every desk must obey these rules — **returning 0 items for a quiet beat is ALWAYS better than padding with filler**:

1. **Primary sources beat secondary summaries:** Always link the actual arXiv paper, lab blog post, engineering write-up, GitHub/benchmark report, YouTube lecture, or direct podcast episode page — never a 3-paragraph AI-generated news rewrite of it.
2. **Zero fabricated URLs:** Copy EVERY URL verbatim from `search_web` or live RSS/API output. (`ingest-story` resolves grounding redirect URLs automatically and live-fetches every page.)
3. **Distinctness rule:** Every story in a daily run must cover a **distinct** event, paper, or idea — never 3 articles covering the same model launch or benchmark result.
4. **Hard rejections (automatically blocked in `agent_ingest.py` too):**
   - **Hard paywalls:** WSJ, FT, Bloomberg, Barron's, The Information, Economist, NYT, Business Insider.
   - **Google News RSS redirect wrappers** (`news.google.com/rss/...`).
   - **Bare root homepages** (`https://openai.com/`, `/blog`, `/news`).
   - **Press-release fluff / listicles / SEO slop** ("Top 10 AI Tools", "X Announces Partnership", generic funding hype).
   - **Non-English headlines** or messy publisher suffixes (`| TechCrunch`, `– YouTube`).
5. **Freshness & Timeless Niche Policy (Enforced in Code):** Default target is ≤ 48–72h for news/evals/releases and ≤ 7d for opinions/podcasts (`agent_ingest.py` filters stale RSS posts automatically and enforces a hard `14d` gate for opinions/news/podcasts and `21d` for papers/systems/education). Rare, genuinely timeless niche technical pieces (`paper`/`systems`/`education`) may pass only if explicitly marked `"timeless": true` (max 2/batch).
6. **Shared Network Signal Store (HN + Reddit):** `research-brief` automatically includes `networkSignals` from `/home/deploy/apps/allthenews/data/signals.sqlite3` (24/7 HN `/newest` non-frontpage gems + occasional front-page breakouts + `old.reddit.com` ML multireddit links). Use it as ONE OF your discovery sources — mainly hidden non-frontpage gems and Reddit technical links, plus occasionally a major front-page ML story.
7. **Factual, crisp headlines:** Tell the reader *what actually happened or what they will learn* (e.g., `"InferGen: Fast Dynamic-Shape PyTorch Inference via Graph-Level Speculation"` rather than `"Researchers Unveil Revolutionary New Inference Framework"`).

---

## Step 4: Create a Ground-Up SmallDocs Concept Explainer for Every Paper

**Every single ML paper** selected for `mlnews.fyi` gets a **regular, scrollable SmallDocs Markdown explainer with 1–2 simple Mermaid diagrams** — **NEVER slides** (slides are cramped on mobile).

**Core Teaching Goal:** Do NOT try to summarize every table or section of the paper. Pick **ONE core concept or mechanism** from the paper and teach it **from the ground up** so an intelligent reader who doesn't know that subfield walks away genuinely learning something new.

### Ground-Up Concept Doc Blueprint (Mobile-First, No Slides, ~450–700 Words)
1. **Top line of `.md` (plain italic, no blockquote — ALWAYS link back to `https://mlnews.fyi`!):**
   ```markdown
   *From [ML News](https://mlnews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs.*
   ```
2. **Title & Paper Link:** `# <Plain-English Concept Title>` + 1-line subtitle with authors, arXiv ID, and link to the original paper.
3. **`## Start with the intuition`:** Teach the foundational idea from scratch with an everyday analogy or concrete picture. Spell out or replace every acronym on first use (`OOD` → "unseen data outside training", `TTFT` → "time to first token", `KV cache` → "attention memory cache", `AUC` → "ranking accuracy").
4. **`## Why the obvious approach breaks`:** Short, clear explanation of the bottleneck or failure mode the paper solves.
5. **`## How the mechanism works` + 1–2 Simple Mermaid Diagrams:** Step-by-step plain-English walkthrough with **1–2 mobile-friendly Mermaid diagrams** (`flowchart TD` preferred for vertical phone reading, `<= 7` nodes, short quoted labels like `A["Input prompt"]`, no raw HTML tags).
6. **`## A tiny worked example`:** Concrete small-scale trace or real empirical result from the paper (read the actual paper — never invent numbers or claims!).
7. **`## What to remember` + Clickable Footer Backlink:** 2–3 crisp bullet takeaways, followed by:
   ```markdown
   ---
   [← Back to ML News (mlnews.fyi)](https://mlnews.fyi) · [Read the original paper (arXiv:...)](https://arxiv.org/abs/...)
   ```

### Save & Publish Publicly
```bash
# 1. Save regular Markdown + Mermaid doc to SmallDocs Cloud (no slide blocks!)
sdoc explainers/<slug>.md --cloud --account 70a5fafa-0737-4666-9939-77533f73ab78 --no-open --json +ml-news +explainer +ai-research +machine-learning

# 2. Publish publicly (no login required for mlnews.fyi readers)
sdoc cloud publish <DOCUMENT_ID> --json
```
Attach the returned `publication.url` (`https://smalldocs.org/p/...`) as `"explainer_url"` on that paper's batch JSON entry (renders the crisp **`SmallDocs explainer`** pill).

---

## Step 5: Code-Enforced Ingest, Drip Pacing & Live Verification

Write the coordinator-reviewed batch to a JSON file and run a **dry-run first** to see every live URL check and rejection reason:

```bash
# 1. Dry-run live URL verification (HTTP status, redirects, paywalls, title-token overlap, 3-layer dedup)
python3 scripts/agent_ingest.py ingest-story --file /tmp/ml_daily_batch.json --publish-now 5 --dry-run

# 2. Queue into live zero-downtime Sharc inbox (NEVER restart SBCL to publish!)
#    - Stories are automatically round-robin interleaved by category
#    - Top 5 publish immediately; the rest drip steadily across the day via backlog.arc
python3 scripts/agent_ingest.py ingest-story --file /tmp/ml_daily_batch.json --publish-now 5

# 3. Ping IndexNow in prod so Google/Bing/AI crawlers pick up fresh hubs & leaderboards
python3 scripts/agent_ingest.py ping-indexnow
```

### Post-Run Verification (Mandatory — Never Trust Exit Code 0 Alone)
Wait ~35 seconds for Sharc's live inbox poller to ingest the drop, then confirm:
1. `GET /ml-health` returns `{"ok": true, ...}`
2. `GET /articles.json?limit=15` returns `HTTP 200` and includes today's newly published stories and `SmallDocs explainer` links.

---

## Step 6: Manual / Fallback Data Overrides

```bash
# Merge or replace OpenRouter traffic snapshot from JSON if public endpoints change
python3 scripts/agent_ingest.py ingest-traffic --file /tmp/traffic_snapshot.json --dry-run
python3 scripts/agent_ingest.py ingest-traffic --file /tmp/traffic_snapshot.json

# Record a newly announced verified benchmark score and recompute takeovers
python3 scripts/agent_ingest.py ingest-eval-score \
  --eval cursorbench --model "Model Name" --provider "OpenAI" \
  --score 71.2 --date 2026-12-17 --cost '$9.80/task' --detail '88K tok · 64 steps'

# Add a brand SVG for a newly appearing lab
python3 scripts/agent_ingest.py ingest-logo --slug newlab --url https://.../newlab.svg
```
