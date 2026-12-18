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
5. **Factual, crisp headlines:** Tell the reader *what actually happened or what they will learn* (e.g., `"InferGen: Fast Dynamic-Shape PyTorch Inference via Graph-Level Speculation"` rather than `"Researchers Unveil Revolutionary New Inference Framework"`).

---

## Step 4: Create a Visual SmallDocs Explainer for Every Paper

**Every single ML paper** selected for `mlnews.fyi` gets a **simple, visual, friendly** 5-slide SmallDocs explainer — built for readers who know a little ML (not PhDs). If a reader leaves with **one new ML concept** and **one clear picture of what the researchers did**, that is a great outcome.

### 5-Slide Blueprint (Plain-English & Visual-First)
1. **Top line of `.md` (plain italic, no blockquote — ALWAYS link back to `https://mlnews.fyi`!):**
   ```markdown
   *From [ML News](https://mlnews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs. Ask your agent: "sdoc me a ..."*
   ```
2. **Slide 1 (`@extends cover`):** Plain-English title (hook a casual ML reader!), 1-line subtitle, authors + arXiv ID.
3. **Slide 2 (`grid 16 9` diagram — The ML Concept):** Crisp 1-line header (`In ML, **<Concept>** ...`) + minimal-text visual diagram showing how the concept works and when it's used.
4. **Slide 3 (`grid 16 9` diagram — The Catch):** Crisp 1-line header (`The catch: ...`) + visual contrast showing why standard approaches fail or hit a bottleneck.
5. **Slide 4 (`grid 16 9` diagram — What This Paper Did):** Crisp 1-line header (`This paper's twist: ...`) + 3-step visual flow with one highlighted focal step (vary accent `#2563eb` / `#15803d` and layout shapes across decks) + one plain-English result strip.
6. **Slide 5 (`@extends closing`) + clickable footer backlink:** One memorable takeaway, `#contact: Read the paper: https://arxiv.org/abs/... · More on https://mlnews.fyi`, followed right below the closing slide fence by:
   ```markdown
   [← Back to ML News (mlnews.fyi)](https://mlnews.fyi) · [Read the original paper (arXiv:...)](https://arxiv.org/abs/...)
   ```
7. **Plain-English Jargon Rule (Mandatory Quality Check):** Spell out or replace PhD acronyms (`OOD` → "unseen rooms/data", `TTFT` → "first-reply wait", `AUC` → "tracking accuracy", `TPOT` → "speed per token") so someone who knows a little ML understands every single slide in 30 seconds.

### Verify, Save & Publish Publicly
```bash
# 1. Headless slide geometry & text-fit check (must pass ok: true)
sdoc slides verify explainers/<slug>.md --json

# 2. Save to SmallDocs Cloud with reusable library tags
sdoc explainers/<slug>.md --cloud --no-open --json +ml-news +slides +ai-research +machine-learning

# 3. Publish publicly (no login required for mlnews.fyi readers)
sdoc cloud publish <DOCUMENT_ID> --json
```
Attach the returned `publication.url` (`https://smalldocs.org/p/...`) as `"explainer_url"` on that paper's batch JSON entry (renders the crisp royal-blue **`SmallDocs explainer ↗`** pill).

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
