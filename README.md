# ML News (`mlnews.fyi`)

Daily machine learning papers, systems deep-dives, podcasts, education guides, and an interactive **Frontier LLM Evals, OpenRouter Traffic, Pricing & Releases** explorer built on Sharc (SBCL/Arc) + a lightweight Python/SQLite telemetry service.

Sister platforms: [Trader News](https://tradernews.fyi) (`espressoplease/trader-news`) · [Venture News](https://venturenews.fyi) (`espressoplease/venture-news`).

## Features
- **Curated Daily ML Feed:**
  - Interleaved mix of **Papers**, **Evals**, **Releases**, **Systems**, **Education**, and **Podcasts** with instant search, category tabs, visited-link checkmarks, podcast Spotify/Apple Podcasts quick-jump pills, and **no-login upvoting** (`POST`-guarded & real-IP deduplicated).
  - **Visual Paper Explainers:** Every research paper is paired with a ground-up [SmallDocs](https://smalldocs.org) concept explainer (regular doc + simple Mermaid diagrams) (`SmallDocs explainer ↗`) so readers can grasp the core ML idea in 30 seconds.
- **Interactive ML Evals & Markets Panel:**
  - **Evals:** 20+ frontier benchmarks (Epoch ECI, CursorBench, FrontierSWE, SWE-bench Verified, Terminal-Bench, ARC-AGI-2, FrontierMath, GPQA Diamond, METR Horizon, Vending-Bench 2, etc.) with interactive **Frontier SOTA History** stage-scrubbing charts (`#1 Overall` + `#1 Open`), visual slide-deck benchmark explainers, and per-eval run costs.
  - **OpenRouter Traffic:** 52-week stacked market share charts (`Tokens`, `Est. Spend`, `Open / API`) with weekly hover scrubbing, lab SVG logos, top models, top apps, and workload breakdowns.
  - **Pricing & Releases:** Live OpenRouter API pricing table (`Cheapest`, `Smartest`, `Newest`, `Largest Ctx`, `Premium`) and newly detected model releases with capability tags and cross-eval model scorecards.
- **Programmatic SEO, AEO & RSS:**
  - Server-rendered hubs at `/evals`, `/eval/<slug>`, `/open-weights`, `/traffic`, `/pricing`, `/releases`, `/labs`, `/lab/<slug>`, `/models`, `/model/<slug>`, `/llms.txt`, `/llms-full.txt`, `/sitemap.xml`, `/robots.txt`, `/rss`, `/rss/podcasts`, and `/rss/education`.

## Running Locally

```bash
# 1. Start the Python/SQLite ML telemetry & SEO service (loopback port 8768)
python3 scripts/ml_service.py --port 8768

# 2. Start the Sharc web server (port 8082)
SHARC_DAEMON=1 PORT=8082 ML_DATA_PORT=8768 SITE_URL=http://localhost:8082 \
  sbcl --control-stack-size 16 --script boot.lisp news.arc
```

## Deploying to Production (`r5c`)

```bash
./deploy/deploy-r5c.sh
```
