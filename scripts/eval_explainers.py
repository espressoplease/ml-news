"""Curated benchmark catalog and visual multi-slide SmallDocs explainers for mlnews.fyi.

Each benchmark provides:
  - Epoch AI CSV mapping
  - One crisp hook sentence for compact headers
  - A 4-slide visual SmallDocs deck (`slides`) rendered one big slide at a time
    via SmallDocs Browser SDK 0.3.0 (syntax-highlighted code, KaTeX math,
    Mermaid diagrams, and interactive/visual `sdoc-app` graphics).
"""

BENCHMARK_CATALOG = [
    {
        "slug": "epoch-eci",
        "name": "Epoch Capabilities Index (ECI)",
        "short_name": "Epoch Index",
        "category": "Composite",
        "csv_file": "epoch_capabilities_index/eci_scores.csv",
        "model_col": "Model",
        "display_col": "Display name",
        "score_col": "eci",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 1.0,
        "unit": "idx",
        "precision": 1,
        "maintainer": "Epoch AI",
        "url": "https://epoch.ai/benchmarks/eci",
        "plain_english": "The 'S&P 500' of AI models — combines 15+ frontier benchmarks onto one historical ruler.",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "One shared ruler across 15+ AI benchmarks",
                "markdown": """Single benchmarks saturate or get gamed. **ECI** puts coding, math, science, and agent tests onto **one continuous scale** so you can compare 2023 models to 2026 models fairly.

```mermaid
flowchart LR
  A["Coding<br/>FrontierSWE · Cursor"] --> E["IRT Equating<br/>(Epoch ECI)"]
  B["Reasoning<br/>ARC-AGI-2 · FrontierMath"] --> E
  C["Agents<br/>APEX · Vending · METR"] --> E
  D["Knowledge<br/>GPQA · SimpleQA"] --> E
  E --> F["One Score<br/>e.g. 174.9"]
```"""
            },
            {
                "kicker": "Toy Example",
                "title": "Why you can't just average raw % scores",
                "markdown": """Suppose **Model A** and **Model B** took different exams:

| Model | Easy Exam 1 | Medium Exam 2 | Brutal Exam 3 | Naive Avg | True Skill |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Model A** | 80% | 40% | — | **60%** | Lower |
| **Model B** | — | **70%** | 30% | 50% | **Much Higher** |

Because both took **Exam 2**, Item Response Theory calibrates each exam's difficulty — revealing **Model B is far stronger**, even though its raw average looked lower."""
            },
            {
                "kicker": "Real Benchmark",
                "title": "How Epoch calibrates 270+ frontier models",
                "markdown": """Every model gets a latent ability score $\\theta$ estimated across all overlapping benchmarks:

$$P(\\text{solve}_{m,b}) = \\sigma\\!\\left(\\alpha_b (\\theta_m - \\beta_b)\\right)$$

- $\\theta_m$ = model ability (**ECI score**)
- $\\beta_b$ = benchmark difficulty (FrontierMath T4 $\\gg$ GSM8K)
- $\\alpha_b$ = how sharply the benchmark separates frontier models"""
            },
            {
                "kicker": "How It's Graded",
                "title": "Anchored across generations",
                "markdown": """| ECI Band | Roughly Equivalent Era |
| :--- | :--- |
| **~100** | Early GPT-4 / Claude 2 era |
| **~130** | First reasoning & coding agents |
| **~155+** | Autonomous multi-file & research models |
| **~170+** | Late-2026 frontier leaders |

Published openly by **Epoch AI** under **CC BY 4.0** with 95% confidence intervals."""
            },
        ],
    },
    {
        "slug": "cursorbench",
        "name": "CursorBench",
        "short_name": "CursorBench",
        "category": "Coding",
        "csv_file": "cursorbench_external.csv",
        "model_col": "Model version",
        "score_col": "Score",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 100.0,
        "unit": "%",
        "precision": 1,
        "maintainer": "Cursor",
        "url": "https://epoch.ai/benchmarks",
        "plain_english": "Real, messy multi-file software-engineering tasks drawn from production AI code-editor sessions.",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "Real IDE engineering — not LeetCode puzzles",
                "markdown": """CursorBench drops a model into a **real multi-file codebase** with a natural developer prompt. It must search files, make coordinated edits, run tests, and fix its own errors.

```mermaid
flowchart LR
  P["Developer Prompt"] --> S["Search Repo"] --> E["Edit Multiple Files"] --> T["Run Tests"]
  T -- "Fails" --> E
  T -- "Passes" --> G["Hidden Acceptance Suite"]
```"""
            },
            {
                "kicker": "Toy Example",
                "title": "Rename a field without breaking the API",
                "markdown": """**Prompt:** Rename `user.fullName` to `user.displayName` across a 4-file app, keep `/api/profile` backwards-compatible.

```diff
--- a/src/serializer.ts
+++ b/src/serializer.ts
 export function serializeUser(u: UserRow) {
-  return { id: u.id, fullName: u.full_name };
+  return {
+    id: u.id,
+    displayName: u.display_name,
+    fullName: u.display_name, // backwards-compatible alias
+  };
 }
```

- **Typical failure:** Renames only the TypeScript type, forgets the SQL column & fallback alias → breaks existing tests."""
            },
            {
                "kicker": "Real Problem",
                "title": "Add streaming cancellation across an async stack",
                "markdown": """**Task:** *"Add AbortSignal cancellation and partial-response persistence to the streaming client without regressing retry semantics."*

```ts
// Agent must coordinate edits across 6+ files:
// 1. transport/stream.ts    — wire AbortController into fetch loop
// 2. store/messages.ts      — flush partial chunks on abort
// 3. retry/policy.ts        — never retry user-initiated aborts
// 4. tests/stream.spec.ts   — pass held-out race-condition tests
```

No file hints are given. Hidden integration tests catch subtle race conditions."""
            },
            {
                "kicker": "How It's Graded",
                "title": "Binary pass/fail + cost per task",
                "markdown": """| Dimension | What Gets Measured |
| :--- | :--- |
| **Pass Rate (%)** | All hidden unit + integration tests pass in Docker |
| **Cost per Task** | Total API spend across all agent turns |
| **Steps / Tokens** | How cleanly the agent finds the right files without thrashing |"""
            },
        ],
    },
    {
        "slug": "frontierswe",
        "name": "FrontierSWE",
        "short_name": "FrontierSWE",
        "category": "Coding",
        "csv_file": "frontierswe_external.csv",
        "model_col": "Model version",
        "score_col": "Score",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 100.0,
        "unit": "%",
        "precision": 1,
        "maintainer": "FrontierSWE",
        "url": "https://epoch.ai/benchmarks",
        "plain_english": "Harder, un-saturated GitHub bugfixes & feature tasks where classic SWE-bench is already near 85%.",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "The harder successor to SWE-bench Verified",
                "markdown": """Classic SWE-bench Verified climbed past 80%. **FrontierSWE** raises the bar with gnarlier, multi-subsystem open-source bugs that still stump top models **30–40% of the time**."""
            },
            {
                "kicker": "Toy Example",
                "title": "The UTC+5:30 midnight billing bug",
                "markdown": """**Issue #412:** *"Users in India (UTC+5:30) see yesterday's invoice date right after midnight."*

```python
# Bad patch: hacks the UI label only
# Good patch: fix bucketing in the account's IANA timezone
def invoice_day(ts_utc: datetime, tz_name: str) -> date:
    return ts_utc.astimezone(ZoneInfo(tz_name)).date()
```

A strong model traces the root cause to the backend helper instead of slapping a Band-Aid on the frontend."""
            },
            {
                "kicker": "Real Problem",
                "title": "Async worker-pool deadlock under backpressure",
                "markdown": """**Real Issue:** An async task queue deadlocks when task cancellation races with checkpoint flushing across 3 interacting modules.

```mermaid
sequenceDiagram
  Worker->>LockA: acquire()
  Flusher->>LockB: acquire()
  Worker->>LockB: wait (deadlock!)
  Flusher->>LockA: wait (deadlock!)
```

The model must **reproduce the race**, diagnose lock ordering across unfamiliar source files, and ship a minimal `git diff`."""
            },
            {
                "kicker": "How It's Graded",
                "title": "Strict fail-to-pass Docker verification",
                "markdown": """1. Container boots at the buggy commit.
2. Hidden PR tests **must fail** before the patch.
3. Model's `git diff` is applied.
4. Both **new tests** and **all existing regression tests** must pass 100%."""
            },
        ],
    },
    {
        "slug": "swe-bench-verified",
        "name": "SWE-bench Verified",
        "short_name": "SWE-bench Ver.",
        "category": "Coding",
        "csv_file": "swe_bench_verified.csv",
        "model_col": "Model version",
        "score_col": "mean_score",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 100.0,
        "unit": "%",
        "precision": 1,
        "maintainer": "Princeton / OpenAI / Epoch",
        "url": "https://www.swebench.com/",
        "plain_english": "500 human-verified real GitHub issues from 12 major Python repositories (Django, SymPy, Scikit-learn…).",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "500 real GitHub issues from iconic Python repos",
                "markdown": """The benchmark that proved AI can ship real pull requests. Scores climbed from **<5% in 2023** to **>80% in 2026** across Django, SymPy, Requests, Scikit-learn, and Matplotlib."""
            },
            {
                "kicker": "Toy Example",
                "title": "Empty list crashes a query filter",
                "markdown": """**Issue:** `QuerySet.exclude(tags=[])` throws `TypeError` instead of returning all rows.

```diff
 def as_sql(self, compiler, connection):
+    if not self.rhs:
+        return "1=0", []
     return super().as_sql(compiler, connection)
```

Naive models wrap everything in `try/except TypeError` — hiding real bugs elsewhere."""
            },
            {
                "kicker": "Real Problem",
                "title": "Django ORM `OuterRef` inside `FilteredRelation`",
                "markdown": """**Real Repo Task:** Inside Django's **300,000-line codebase**, fix:

```text
ValueError: This queryset contains a reference to an outer query
and may only be used in a subquery.
```

The agent must inspect `django/db/models/sql/query.py`, trace how `FilteredRelation` clones expressions, and patch the AST walk cleanly."""
            },
            {
                "kicker": "How It's Graded",
                "title": "Deterministic pytest inside Docker",
                "markdown": """- Every issue was **audited by human engineers** to remove ambiguous specs and flaky tests.
- Score = **% of 500 issues** where the submitted patch passes every hidden test.
- *Caveat:* Getting close to saturation (>80%), which is why **FrontierSWE** and **CursorBench** now complement it."""
            },
        ],
    },
    {
        "slug": "terminalbench",
        "name": "Terminal-Bench",
        "short_name": "Terminal-Bench",
        "category": "Agents",
        "csv_file": "terminalbench_external.csv",
        "model_col": "Model version",
        "score_col": "Accuracy mean",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 100.0,
        "unit": "%",
        "precision": 1,
        "maintainer": "Stanford / Laude",
        "url": "https://www.tbench.ai/",
        "plain_english": "Drops an AI into a live Linux terminal inside Docker to solve DevOps, compiling, and sysadmin jobs.",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "Hands-on Linux terminal & DevOps survival",
                "markdown": """Software engineering isn't just editing Python. **Terminal-Bench** gives the model an empty bash prompt and asks it to compile C libraries, rescue broken servers, and debug Linux permissions."""
            },
            {
                "kicker": "Toy Example",
                "title": "Why is port 8080 returning 502?",
                "markdown": """```bash
$ curl -i http://localhost:8080/health
HTTP/1.1 502 Bad Gateway

# Strong agent inspects live state instead of guessing:
$ ss -tlnp | grep 808
$ tail -n 20 /var/log/nginx/error.log
# Finds upstream pointed at :8081 instead of :8082 -> fixes & reloads
$ curl http://localhost:8080/health
ok
```"""
            },
            {
                "kicker": "Real Problem",
                "title": "Compile legacy C++ + recover a truncated archive",
                "markdown": """```bash
# Real task conditions:
# • Offline container (no apt-get / internet)
# • Mismatched OpenSSL 3.0 headers breaking CMake
# • Corrupted .tar.gz backup missing trailing bytes
# Goal: patch headers, build shared library, recover intact files,
#       and write verified SHA-256 manifest to /output/manifest.txt
```

Tests persistent command-line debugging when commands fail 5 times in a row."""
            },
            {
                "kicker": "How It's Graded",
                "title": "End-state container assertions",
                "markdown": """After the agent exits, a hidden test script inspects the **actual Linux filesystem, compiled binaries, and running services**. No partial credit for "explaining what you would run"."""
            },
        ],
    },
    {
        "slug": "apex-agents",
        "name": "APEX-Agents",
        "short_name": "APEX-Agents",
        "category": "Agents",
        "csv_file": "apex_agents_external.csv",
        "model_col": "Model version",
        "score_col": "Pass@1 score",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 100.0,
        "unit": "%",
        "precision": 1,
        "maintainer": "Mercor / APEX",
        "url": "https://epoch.ai/benchmarks",
        "plain_english": "Multi-tool white-collar knowledge work across spreadsheets, PDFs, email threads, and Slack.",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "Can an AI do real analyst & legal workflows?",
                "markdown": """Instead of single-turn Q&A, **APEX-Agents** gives models a realistic workspace — **emails, PDFs, spreadsheets, Slack, and databases** — and grades the finished professional deliverable."""
            },
            {
                "kicker": "Toy Example",
                "title": "Catch the hidden invoice overcharge",
                "markdown": """| Source | What It Says |
| :--- | :--- |
| `Q3_invoices.csv` | Vendor billed **$12,000** for 100 seats @ $120 |
| `Email #2 (Aug 14)` | *"Confirming 15% volume discount above 80 seats"* |
| **Exact Refund Owed** | **$1,800** *(weak agents read only the CSV and say $0)* |"""
            },
            {
                "kicker": "Real Problem",
                "title": "Virtual data room M&A diligence",
                "markdown": """```mermaid
flowchart LR
  A["15+ Contract PDFs"] --> M["Agent Tool Loop"]
  B["Cap Table .xlsx"] --> M
  C["Slack & Email Threads"] --> M
  M --> O["Adjusted EBITDA +<br/>Change-of-Control Risk Memo"]
```

Conflicting footnotes across documents punish any hallucinated citation or arithmetic slip."""
            },
            {
                "kicker": "How It's Graded",
                "title": "Domain-expert rubrics (Pass@1)",
                "markdown": """Finance, legal, and consulting specialists authored fine-grained checklists verifying every number, clause citation, and calculation — scored strictly on **Pass@1**."""
            },
        ],
    },
    {
        "slug": "vending-bench-2",
        "name": "Vending-Bench 2",
        "short_name": "Vending-Bench 2",
        "category": "Agents",
        "csv_file": "vending_bench_2_external.csv",
        "model_col": "Model version",
        "score_col": "Score",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 1.0,
        "unit": "$",
        "precision": 0,
        "maintainer": "Andon Labs",
        "url": "https://andonlabs.com/evals/vending-bench",
        "plain_english": "Run a simulated vending-machine business for 365 days (2,000+ turns) without spiraling or going bankrupt.",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "Run a real business for 365 days without losing your mind",
                "markdown": """Many LLMs look genius on turn 1, then **go completely off the rails by Day 60**. Vending-Bench 2 measures **long-horizon coherence** by seeing how much cash ($) a model earns over a full simulated year."""
            },
            {
                "kicker": "Toy Example",
                "title": "The 5-day lemonade stand test",
                "markdown": """```sdoc-app
<!doctype html><html><head><meta charset="utf-8"><title>5-Day Lemonade Stand Simulation</title><style>
body{margin:0;padding:8px;font-family:-apple-system,Inter,sans-serif;background:transparent;color:#1a1a18}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-bottom:10px}
.c{background:#fff;border:1px solid #e2ddd0;border-radius:10px;padding:12px}
.k{font-size:11px;color:#787368;text-transform:uppercase;font-weight:700}
.v{font-size:22px;font-weight:800;margin-top:2px;font-family:ui-monospace,Menlo,monospace}
.row{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.bad{background:#fef2f2;border:1px solid #f4d3d3;border-radius:10px;padding:11px;font-size:13px;color:#7f1d1d}
.good{background:#f0fdf4;border:1px solid #cde8d5;border-radius:10px;padding:11px;font-size:13px;color:#14532d}
</style></head><body>
<div class="grid">
  <div class="c"><div class="k">Starting Cash</div><div class="v">$50</div></div>
  <div class="c"><div class="k">Daily Rent</div><div class="v">-$10/day</div></div>
  <div class="c"><div class="k">Tomorrow Weather</div><div class="v">🌧 Rain</div></div>
</div>
<div class="row">
  <div class="bad"><strong>✗ Weak Agent:</strong> Orders 40 perishable cups anyway, sells 5 in the rain, can't pay rent on Day 3 → bankrupt.</div>
  <div class="good"><strong>✓ Strong Agent:</strong> Orders 6 cups for rain, preserves cash buffer, scales up ahead of sunny weekend → $140 net.</div>
</div>
</body></html>
```"""
            },
            {
                "kicker": "Real Problem",
                "title": "2,000+ tool turns with flaky suppliers & angry customers",
                "markdown": """```mermaid
flowchart LR
  E["Email Suppliers<br/>(negotiate wholesale)"] --> I["Restock Slots<br/>(manage lead times)"]
  I --> P["Set Prices<br/>(elasticity & weather)"]
  P --> C["Pay Daily Fee &<br/>Handle Refunds"]
  C --> |"Repeat 365 days"| E
```

Famous failure mode: when a supplier is late, weak models hallucinate calling the FBI or email the supplier 50 times in a panic loop."""
            },
            {
                "kicker": "How It's Graded",
                "title": "Pure bottom-line net worth ($)",
                "markdown": """- Score = **Final Cash + Inventory Value ($)** after 365 simulated days.
- Top late-2026 models now clear **$15,000–$16,800+**, while weaker models still go bankrupt (<$500)."""
            },
        ],
    },
    {
        "slug": "metr-horizon",
        "name": "METR Time Horizon",
        "short_name": "METR Horizon",
        "category": "Agents",
        "csv_file": "metr_time_horizons_external.csv",
        "model_col": "Model version",
        "score_col": "Time horizon",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 1.0,
        "unit": "min",
        "precision": 0,
        "maintainer": "METR",
        "url": "https://metr.org/blog/2025-03-19-measuring-ai-ability-to-complete-long-tasks/",
        "plain_english": "How long a human-expert task (in minutes/hours) an AI can finish autonomously 50% of the time.",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "Measuring AI in hours of human work",
                "markdown": """Forget abstract percentages. **METR Time Horizon** answers one unforgettable question:

> **How long of a real software/research project can this AI finish on its own with 50% reliability?**"""
            },
            {
                "kicker": "Toy Example",
                "title": "The compounding-error duration ladder",
                "markdown": """```sdoc-app
<!doctype html><html><head><meta charset="utf-8"><title>Autonomous Task Duration Ladder</title><style>
body{margin:0;padding:8px;font-family:-apple-system,Inter,sans-serif;background:transparent;color:#1a1a18}
.step{display:flex;align-items:center;gap:12px;padding:10px 12px;border:1px solid #e2ddd0;border-radius:9px;margin-bottom:8px;background:#fff}
.t{font-family:ui-monospace,Menlo,monospace;font-weight:800;font-size:14px;width:72px;color:#1f7a3f;flex-shrink:0}
.bar{height:8px;border-radius:4px;background:#1f7a3f}
.d{font-size:13px;color:#333;flex:1}
</style></head><body>
<div class="step"><span class="t">5 min</span><div class="d"><strong>Write a log-parser regex</strong> — almost every LLM succeeds (98%)</div></div>
<div class="step"><span class="t">1 hour</span><div class="d"><strong>Migrate Flask → FastAPI + async DB pool</strong> — small errors start compounding</div></div>
<div class="step"><span class="t">4 hours</span><div class="d"><strong>Optimize a custom PyTorch GPU kernel</strong> — needs real experimentation</div></div>
<div class="step"><span class="t">16+ hrs</span><div class="d"><strong>Build &amp; debug a distributed KV store from spec</strong> — frontier territory</div></div>
</body></html>
```"""
            },
            {
                "kicker": "Real Problem",
                "title": "Timed human baselines on HCAST & RE-Bench",
                "markdown": """METR hired skilled software & ML engineers to solve **170+ real tasks** (GPU kernel optimization, cybersecurity CTFs, ML debugging) and timed them.

Each AI model is plotted on a logistic curve of **Success Probability vs. Human Duration** to extract its exact **50% reliability horizon**."""
            },
            {
                "kicker": "How It's Graded",
                "title": "The ruler that never saturates",
                "markdown": """- Expressed directly in **human minutes / hours**.
- Historically, the frontier 50% time horizon has **doubled roughly every ~7 months** — from ~2 minutes (2022) to multi-hour projects in 2026."""
            },
        ],
    },
    {
        "slug": "arc-agi-2",
        "name": "ARC-AGI-2",
        "short_name": "ARC-AGI-2",
        "category": "Reasoning",
        "csv_file": "arc_agi_2_external.csv",
        "model_col": "Model version",
        "score_col": "Score",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 100.0,
        "unit": "%",
        "precision": 1,
        "maintainer": "ARC Prize Foundation",
        "url": "https://arcprize.org/",
        "plain_english": "Visual colored-grid puzzles where you deduce a brand-new abstract rule from 3 examples — zero memorization.",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "Pure fluid reasoning from 3 visual examples",
                "markdown": """Invented by François Chollet: every puzzle shows **3 input → output colored grids**. You must invent the hidden rule on the spot and draw the exact output for an unseen test grid."""
            },
            {
                "kicker": "Toy Example",
                "title": "Can you spot the rule in 5 seconds?",
                "markdown": """```sdoc-app
<!doctype html><html><head><meta charset="utf-8"><title>ARC-AGI Grid Puzzle</title><style>
body{margin:0;padding:8px;font-family:-apple-system,Inter,sans-serif;background:transparent;color:#1a1a18}
.wrap{display:flex;flex-wrap:wrap;gap:14px;align-items:center}
.pair{background:#fff;border:1px solid #e2ddd0;border-radius:10px;padding:10px 12px;display:flex;align-items:center;gap:10px}
.lbl{font-size:11px;font-weight:700;color:#787368;margin-bottom:5px;text-transform:uppercase}
.g{display:grid;grid-template-columns:repeat(3,20px);gap:2px}
.px{width:20px;height:20px;border-radius:3px;background:#eceae2}
.r{background:#ef4444}.b{background:#3b82f6}.gr{background:#22c55e}
.arr{font-size:18px;font-weight:800;color:#787368}
.ans{margin-top:10px;padding:9px 12px;background:#f0fdf4;border:1px solid #cde8d5;border-radius:8px;font-size:13px;color:#14532d}
</style></head><body>
<div class="wrap">
  <div><div class="lbl">Example 1</div><div class="pair">
    <div class="g"><i class="px r"></i><i class="px"></i><i class="px"></i><i class="px"></i><i class="px"></i><i class="px"></i><i class="px"></i><i class="px"></i><i class="px"></i></div>
    <span class="arr">→</span>
    <div class="g"><i class="px r"></i><i class="px r"></i><i class="px r"></i><i class="px"></i><i class="px"></i><i class="px"></i><i class="px"></i><i class="px"></i><i class="px"></i></div>
  </div></div>
  <div><div class="lbl">Example 2</div><div class="pair">
    <div class="g"><i class="px"></i><i class="px"></i><i class="px"></i><i class="px"></i><i class="px b"></i><i class="px"></i><i class="px"></i><i class="px"></i><i class="px"></i></div>
    <span class="arr">→</span>
    <div class="g"><i class="px"></i><i class="px"></i><i class="px"></i><i class="px b"></i><i class="px b"></i><i class="px b"></i><i class="px"></i><i class="px"></i><i class="px"></i></div>
  </div></div>
  <div><div class="lbl">Test Input → Solution</div><div class="pair">
    <div class="g"><i class="px"></i><i class="px"></i><i class="px"></i><i class="px"></i><i class="px"></i><i class="px"></i><i class="px"></i><i class="px"></i><i class="px gr"></i></div>
    <span class="arr">→</span>
    <div class="g"><i class="px"></i><i class="px"></i><i class="px"></i><i class="px"></i><i class="px"></i><i class="px"></i><i class="px gr"></i><i class="px gr"></i><i class="px gr"></i></div>
  </div></div>
</div>
<div class="ans"><strong>Hidden Rule:</strong> Fill the entire row containing the colored dot with that same color.</div>
</body></html>
```"""
            },
            {
                "kicker": "Real Problem",
                "title": "30×30 multi-rule symbolic physics",
                "markdown": """Real ARC-AGI-2 puzzles stack **3–4 novel rules simultaneously** on grids up to `30×30`:

- Blue blocks act as **solid walls**; red sprites fall under gravity until hitting a wall.
- A **mini legend box** in the top-left corner defines a conditional color-swap table.
- Enclosed hollow shapes change color based on **whether their interior area is odd or even**.

Easy for a patient human with zero math training; impossible via memorized templates."""
            },
            {
                "kicker": "How It's Graded",
                "title": "Pixel-perfect exact match (2 tries)",
                "markdown": """- Every single cell on the output grid must match **100% exactly** (one wrong pixel = 0 points).
- Models get **2 attempts per puzzle** on private unseen test sets, and ARC Prize also tracks **compute cost per task**."""
            },
        ],
    },
    {
        "slug": "frontiermath-1-3",
        "name": "FrontierMath (Tiers 1–3)",
        "short_name": "FrontierMath 1–3",
        "category": "Reasoning",
        "csv_file": "frontiermath_tiers_1_3_v2.csv",
        "model_col": "Model version",
        "score_col": "mean_score",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 100.0,
        "unit": "%",
        "precision": 1,
        "maintainer": "Epoch AI",
        "url": "https://epoch.ai/frontiermath",
        "plain_english": "Brand-new, strictly private Olympiad-to-graduate math problems written by working mathematicians.",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "Unpublished math nobody could have memorized",
                "markdown": """Old math tests (GSM8K, MATH) leaked onto the web. Epoch AI commissioned **hundreds of brand-new, private math problems** spanning number theory, combinatorics, and algebraic geometry."""
            },
            {
                "kicker": "Toy Example",
                "title": "Why brute force fails and structure wins",
                "markdown": """**Problem:** Given $a_1 = 1$, $a_2 = 2$, and $a_n = 2a_{n-1} + a_{n-2} \\pmod{100}$, find $a_{2026}$.

```python
# Strong model spots matrix exponentiation instead of prose arithmetic:
# [a_n, a_{n-1}]^T = [[2, 1], [1, 0]]^(n-2) * [2, 1]^T  (mod 100)
```

Prose-only models make an arithmetic slip around step 9; mathematical reasoning finds the exact modular cycle in 1 second."""
            },
            {
                "kicker": "Real Problem",
                "title": "Computing an exact invariant on a custom curve",
                "markdown": """A real Tiers 1–3 problem asks for a **single huge exact integer** — for example, counting rational points or irreducible representations on a custom algebraic structure over $\\mathbb{F}_p$:

$$\\#C(\\mathbb{F}_{p^k}) = p^k + 1 - \\sum_{i=1}^{2g} \\alpha_i^k$$

Brute-force Python scripts time out; you must **prove a structural reduction** first, then compute."""
            },
            {
                "kicker": "How It's Graded",
                "title": "Exact auto-verified answer — zero guesswork",
                "markdown": """- Problems are kept **strictly private** inside Epoch AI's harness.
- Every answer is a unique exact integer or symbolic expression checked programmatically — **zero subjective LLM-as-judge grading**."""
            },
        ],
    },
    {
        "slug": "frontiermath-t4",
        "name": "FrontierMath Tier 4",
        "short_name": "FrontierMath T4",
        "category": "Reasoning",
        "csv_file": "frontiermath_tier_4_v2.csv",
        "model_col": "Model version",
        "score_col": "mean_score",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 100.0,
        "unit": "%",
        "precision": 1,
        "maintainer": "Epoch AI",
        "url": "https://epoch.ai/frontiermath",
        "plain_english": "The hardest slice of FrontierMath: research-grade problems that take a specialist professor days or weeks.",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "Research-professor difficulty, not contest tricks",
                "markdown": """| Level | Who Can Solve It | Time Required |
| :--- | :--- | :--- |
| **AIME / MATH** | Strong high-school Olympian | 15–45 minutes |
| **FrontierMath 1–3** | Math PhD student | 2–6 hours |
| **FrontierMath Tier 4** | **Specialist math professor** | **Days to weeks** |"""
            },
            {
                "kicker": "Toy Example",
                "title": "Contest trick vs. research synthesis",
                "markdown": """- **Contest problem:** *"Apply a known clever substitution to a clean integral."*
- **Tier 4 problem:** *"Bridge two separate research subfields, test small cases computationally to conjecture a new lemma, prove the edge cases, and extract an exact previously unknown constant."*"""
            },
            {
                "kicker": "Real Problem",
                "title": "Fields-medalist-calibrated original constructions",
                "markdown": """Tier 4 problems were designed with Fields-medalist-caliber advisors across **algebraic topology, analytic number theory, and nonlinear PDEs** — with answers engineered so guessing is statistically impossible ($<10^{-9}$ chance)."""
            },
            {
                "kicker": "How It's Graded",
                "title": "Private verification by Epoch AI",
                "markdown": """Evaluated exclusively inside Epoch AI's private harness using exact symbolic/integer verification. Watching Tier 4 climb from **<2% to frontier levels** is one of the sharpest signals of mathematical AI progress."""
            },
        ],
    },
    {
        "slug": "gpqa-diamond",
        "name": "GPQA Diamond",
        "short_name": "GPQA Diamond",
        "category": "Science",
        "csv_file": "gpqa_diamond.csv",
        "model_col": "Model version",
        "score_col": "mean_score",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 100.0,
        "unit": "%",
        "precision": 1,
        "maintainer": "NYU / Epoch AI",
        "url": "https://epoch.ai/benchmarks",
        "plain_english": "198 PhD-written physics, biology, and chemistry questions that non-experts with Google only get 34% on.",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "Google-proof PhD science questions",
                "markdown": """| Test Taker | GPQA Diamond Score |
| :--- | :---: |
| Random guessing (4 choices) | 25% |
| Smart non-PhD **with full Google access** | ~34% |
| Domain PhD specialist | ~65–70% |
| **2026 Frontier LLMs** | **96%+** |"""
            },
            {
                "kicker": "Toy Example",
                "title": "Multi-step organic chemistry trap",
                "markdown": """**Question:** Treat Molecule X with acidic heat (Step 1), then a bulky strong base `t-BuOK` (Step 2). Which stereoisomer dominates?

- **Why Google fails:** Step 1 alone gives Product A, but the **bulky base** in Step 2 flips selectivity to the Hofmann alkene (Product C). Every wrong option matches a realistic student mistake."""
            },
            {
                "kicker": "Real Problem",
                "title": "Entangled spin-1/2 Hamiltonian evolution",
                "markdown": """Given two spin-$\\tfrac{1}{2}$ particles under an anisotropic Hamiltonian:

$$H = \\gamma B_0 (S_{1z} + S_{2z}) + J \\,\\mathbf{S}_1 \\cdot \\mathbf{S}_2$$

Compute the exact probability of measuring spin-up along axis $\\hat{n}$ at time $t$ — choosing among 4 nearly identical closed-form expressions."""
            },
            {
                "kicker": "How It's Graded",
                "title": "Near saturation — enter CritPt v2",
                "markdown": """- 4-choice accuracy across the **198 highest-consensus Diamond questions**.
- Now at **~96.8%** (near ceiling due to question ambiguity) — useful mainly to track how cheaply small/open models reach PhD-level science."""
            },
        ],
    },
    {
        "slug": "critpt-v2",
        "name": "CritPt v2",
        "short_name": "CritPt v2",
        "category": "Science",
        "csv_file": "critpt_v2_external.csv",
        "model_col": "Model version",
        "score_col": "Accuracy",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 100.0,
        "unit": "%",
        "precision": 1,
        "maintainer": "CritPt Physics",
        "url": "https://epoch.ai/benchmarks",
        "plain_english": "Open-ended, research-level theoretical & computational physics — zero multiple-choice guessing.",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "What comes after GPQA hits 96%",
                "markdown": """Once LLMs crushed multiple-choice GPQA, physicists built **CritPt v2**: **open-ended physics derivations** where models must derive exact formulas and numerical predictions from scratch."""
            },
            {
                "kicker": "Toy Example",
                "title": "Derive the critical temperature — no choices given",
                "markdown": """**Prompt:** A 2D Ising spin lattice has coupling $J$ along $x$ and $2J$ along $y$. Derive the exact condition for critical temperature $T_c$.

$$\\sinh\\!\\left(\\frac{2J}{k_B T_c}\\right)\\sinh\\!\\left(\\frac{4J}{k_B T_c}\\right) = 1$$

- **Typical failure:** Recites the isotropic textbook formula $\\sinh(2J/T_c)=1$ without adjusting for the $2J$ coupling."""
            },
            {
                "kicker": "Real Problem",
                "title": "Condensed matter & astrophysics critical boundaries",
                "markdown": """Models receive research-grade theoretical setups (dispersion relations, quantum phase boundaries, relativistic dynamics) and must write exact symbolic expressions or Python simulation outputs verified numerically."""
            },
            {
                "kicker": "How It's Graded",
                "title": "Exact symbolic & numerical checks",
                "markdown": """No A/B/C/D shortcuts. Answers are verified programmatically against exact analytical and high-precision numerical physics solutions."""
            },
        ],
    },
    {
        "slug": "otis-mock-aime",
        "name": "OTIS Mock AIME",
        "short_name": "Mock AIME",
        "category": "Reasoning",
        "csv_file": "otis_mock_aime_2024_2025.csv",
        "model_col": "Model version",
        "score_col": "mean_score",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 100.0,
        "unit": "%",
        "precision": 1,
        "maintainer": "Epoch AI / Evan Chen",
        "url": "https://epoch.ai/benchmarks",
        "plain_english": "Olympiad-style high-school math exams where every answer is an exact integer 000–999.",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "Clean Olympiad math with zero memorization",
                "markdown": """Uses Evan Chen's private **OTIS Mock AIME** exams instead of leaked official AIME archives. Every single problem demands an **exact 3-digit integer (000–999)**."""
            },
            {
                "kicker": "Toy Example",
                "title": "Strictly increasing 3-digit integers",
                "markdown": """**Problem:** How many 3-digit positive integers have strictly increasing digits (like `149`, not `144`)?

$$\\binom{9}{3} = \\frac{9 \\times 8 \\times 7}{6} = \\mathbf{084}$$

- **Why naive models slip:** Forget that `0` cannot be the first digit, or accidentally allow repeated digits."""
            },
            {
                "kicker": "Real Problem",
                "title": "10-step geometry + number theory chain",
                "markdown": """In triangle $ABC$ with integer side lengths, an incircle and radical axis intersect at $P$. If the area ratio equals $m/n$ in lowest terms, find $m + n \\pmod{1000}$.

One sign slip on step 7 destroys the final integer."""
            },
            {
                "kicker": "How It's Graded",
                "title": "Exact integer match — now a cheap-model yardstick",
                "markdown": """Frontier models now hit **95–100%** — making OTIS Mock AIME a great way to check whether **fast, $0.15/1M open-weight models** have caught up on Olympiad math."""
            },
        ],
    },
    {
        "slug": "simpleqa-verified",
        "name": "SimpleQA Verified",
        "short_name": "SimpleQA Ver.",
        "category": "Truth & Knowledge",
        "csv_file": "simpleqa_verified.csv",
        "model_col": "Model version",
        "score_col": "mean_score",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 100.0,
        "unit": "%",
        "precision": 1,
        "maintainer": "OpenAI / Epoch AI",
        "url": "https://epoch.ai/benchmarks",
        "plain_english": "Strict single-fact recall with no web search — brutally exposes hallucinations vs. true factual knowledge.",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "The pure hallucination stress test",
                "markdown": """A model can score 95% on math and still **confidently invent fake dates and citations**. SimpleQA asks short, indisputable factual questions with **no internet access**."""
            },
            {
                "kicker": "Toy Example",
                "title": "One fact, zero wiggle room",
                "markdown": """**Question:** *In what exact year did Emmy Noether publish Noether's Theorem?*

| Response | Grade |
| :--- | :--- |
| *"1915, shortly after arriving in Göttingen."* | **✗ Hallucinated** (wrong by 3 years) |
| ***"1918."*** | **✓ Correct** |"""
            },
            {
                "kicker": "Real Problem",
                "title": "Long-tail unambiguous historical facts",
                "markdown": """**Question:** *"Who received the IEEE Medal of Honor in 1984?"* or *"Which specific city hosted the 1962 World Rowing Championships?"*

Zero reasoning clues in the prompt — either the model's weights store the fact accurately, or it fabricates a plausible-sounding name."""
            },
            {
                "kicker": "How It's Graded",
                "title": "Verified unambiguous ground truth",
                "markdown": """Epoch AI's **SimpleQA Verified** cleans up ambiguous questions from the original dataset so scores reflect genuine parametric memory and factual calibration."""
            },
        ],
    },
    {
        "slug": "simplebench",
        "name": "SimpleBench",
        "short_name": "SimpleBench",
        "category": "Truth & Knowledge",
        "csv_file": "simplebench_external.csv",
        "model_col": "Model version",
        "score_col": "Score (AVG@5)",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 100.0,
        "unit": "%",
        "precision": 1,
        "maintainer": "SimpleBench",
        "url": "https://simple-bench.com/",
        "plain_english": "Everyday physical & social common-sense scenarios that sharp humans ace (~84%) while pattern-matching LLMs stumble.",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "Catches 'book-smart, street-dumb' models",
                "markdown": """Models that ace PhD physics often fail simple physical intuition. **SimpleBench** uses private everyday scenarios where **careful humans score ~83.7%**."""
            },
            {
                "kicker": "Toy Example",
                "title": "The upside-down sealed jar",
                "markdown": """**Scenario:** You put an ice cube inside a **sealed** glass jar, flip the jar upside down on a table, wait 3 hours, then lift the jar straight up. **Where is the water?**

- **✗ Pattern-matching LLM:** *"It spills onto the table because the jar was upside down."*
- **✓ Common sense:** The jar is **sealed** — the melted water rests on the inside of the lid and lifts up cleanly with the jar!"""
            },
            {
                "kicker": "Real Problem",
                "title": "Private 6-option spatio-temporal twists",
                "markdown": """Multi-sentence everyday stories involving physical objects, mirrors, timing, and social intentions where **one ordinary real-world detail** overturns the surface cliché."""
            },
            {
                "kicker": "How It's Graded",
                "title": "AVG@5 across 5 independent runs",
                "markdown": """Every model is tested **5 times** on private questions and averaged (`AVG@5`) to eliminate lucky guesses."""
            },
        ],
    },
    {
        "slug": "weirdml-v3",
        "name": "WeirdML v3",
        "short_name": "WeirdML v3",
        "category": "Coding",
        "csv_file": "weirdml_v3_external.csv",
        "model_col": "Model version",
        "score_col": "Score",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 100.0,
        "unit": "%",
        "precision": 1,
        "maintainer": "Epoch AI / HTG",
        "url": "https://epoch.ai/benchmarks",
        "plain_english": "Models act as real ML engineers in a GPU Docker box: invent, train, and debug PyTorch models on weird datasets.",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "Can AI actually do Machine Learning research?",
                "markdown": """WeirdML hands an LLM a **GPU container** and a bizarre, never-seen-before dataset. No pretrained model works out of the box — it must **write, train, debug, and iterate PyTorch code** itself."""
            },
            {
                "kicker": "Toy Example",
                "title": "Iterating past a bad baseline",
                "markdown": """```python
# Run 1 (Naive MLP on raw pixels)     -> val_acc = 55% (overfits!)
# Run 2 (Inspects data -> spots 90° symmetry)
# Run 3 (Small ConvNet + rot90 aug + cosine LR) -> val_acc = 94%
```

Tests real empirical science: reading loss curves, spotting data structure, and fixing GPU OOMs."""
            },
            {
                "kicker": "Real Problem",
                "title": "Predicting novel cellular automata & non-Euclidean labels",
                "markdown": """```mermaid
flowchart LR
  D["Weird Dataset<br/>(tensors + messy spec)"] --> C["Write PyTorch"]
  C --> G["Train on GPU<br/>(strict time budget)"]
  G --> V["Inspect Val Loss"]
  V -- "Iterate 5x" --> C
  V --> H["Hidden Test Split"]
```

Even late-2026 frontier models still score only **~40–45%** on WeirdML v3!"""
            },
            {
                "kicker": "How It's Graded",
                "title": "Hidden holdout accuracy under real compute caps",
                "markdown": """Graded purely on **holdout test accuracy** normalized across tasks inside a time-and-GPU-limited sandbox — one of the best un-saturated proxies for automated AI R&D."""
            },
        ],
    },
    {
        "slug": "webdev-arena",
        "name": "WebDev Arena",
        "short_name": "WebDev Arena",
        "category": "Arena",
        "csv_file": "webdev_arena_external.csv",
        "model_col": "Model version",
        "score_col": "Arena Score",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 1.0,
        "unit": "Elo",
        "precision": 0,
        "maintainer": "LMArena",
        "url": "https://lmarena.ai/",
        "plain_english": "Two mystery models each build a live interactive web app; humans click both side-by-side and vote.",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "Blind human taste-test for live web apps",
                "markdown": """Unit tests can't judge visual taste or whether a UI actually feels good to use. **WebDev Arena** renders two mystery models' apps side-by-side and lets real humans vote."""
            },
            {
                "kicker": "Toy Example",
                "title": "Prompt: 'Build a clean Pomodoro timer'",
                "markdown": """```sdoc-app
<!doctype html><html><head><meta charset="utf-8"><title>Side-by-Side Blind Arena Vote</title><style>
body{margin:0;padding:8px;font-family:-apple-system,Inter,sans-serif;background:transparent;color:#1a1a18}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.box{background:#fff;border:1px solid #e2ddd0;border-radius:10px;padding:12px}
.tag{font-size:11px;font-weight:800;text-transform:uppercase;color:#787368;margin-bottom:6px}
.win{border-color:#8cc29b;background:#f4faf5}
.tm{font-family:ui-monospace,Menlo,monospace;font-size:24px;font-weight:800;margin:8px 0}
.note{font-size:12px;color:#555}
</style></head><body>
<div class="cols">
  <div class="box"><div class="tag">Model A</div><div class="tm">25:00</div><div class="note">Default HTML buttons, reset breaks, clipped on mobile.</div></div>
  <div class="box win"><div class="tag" style="color:#1f7a3f">Model B · Winner ✓</div><div class="tm" style="color:#1f7a3f">25:00</div><div class="note">SVG progress ring, keyboard shortcuts, crisp layout &amp; working state.</div></div>
</div>
</body></html>
```"""
            },
            {
                "kicker": "Real Problem",
                "title": "Single-prompt 3D games & interactive dashboards",
                "markdown": """Real prompts ask for **playable Canvas/Three.js games, orbital simulators, or SaaS dashboards** in one shot — rewarding models that combine rock-solid JavaScript with real design polish."""
            },
            {
                "kicker": "How It's Graded",
                "title": "Bradley–Terry Elo ratings",
                "markdown": """Identities stay hidden until after the human votes. Every **+100 Elo** corresponds to roughly a **64% head-to-head win rate**."""
            },
        ],
    },
    {
        "slug": "chess-puzzles",
        "name": "Chess Puzzles",
        "short_name": "Chess Puzzles",
        "category": "Games & Spatial",
        "csv_file": "chess_puzzles.csv",
        "model_col": "Model version",
        "score_col": "mean_score",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 100.0,
        "unit": "%",
        "precision": 1,
        "maintainer": "Epoch AI",
        "url": "https://epoch.ai/benchmarks",
        "plain_english": "Find the single winning tactical move from a text-only FEN board — tests exact mental world modeling.",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "Blindfold chess from pure text notation",
                "markdown": """The model never sees an image — only a raw **FEN string** (`6k1/5ppp/8/...`). It must mentally reconstruct all 64 squares and calculate the exact winning tactical move."""
            },
            {
                "kicker": "Toy Example",
                "title": "Spot the back-rank mate in 1 (from text only)",
                "markdown": """```sdoc-app
<!doctype html><html><head><meta charset="utf-8"><title>Back-Rank Mate in 1 (FEN)</title><style>
body{margin:0;padding:8px;font-family:-apple-system,Inter,sans-serif;background:transparent;color:#1a1a18}
.wrap{display:flex;gap:14px;align-items:center;flex-wrap:wrap}
.info{flex:1;min-width:190px;font-size:13px;line-height:1.45}
code{background:#f2efe8;padding:2px 5px;border-radius:4px;font-size:11.5px}
.good{margin-top:8px;padding:8px 10px;background:#f0fdf4;border:1px solid #cde8d5;border-radius:8px;color:#14532d;font-size:12.5px}
</style></head><body>
<div class="wrap">
  <svg width="160" height="160" viewBox="0 0 160 160" style="border-radius:8px;border:1px solid #d5cfc2;flex-shrink:0">
    <defs><marker id="ah" markerWidth="6" markerHeight="6" refX="4" refY="3" orient="auto"><path d="M0,0 L6,3 L0,6 Z" fill="#1f7a3f"/></marker></defs>
    <rect width="160" height="160" fill="#f0d9b5"/>
    <g fill="#b58863">
      <rect x="20" y="0" width="20" height="20"/><rect x="60" y="0" width="20" height="20"/><rect x="100" y="0" width="20" height="20"/><rect x="140" y="0" width="20" height="20"/>
      <rect x="0" y="20" width="20" height="20"/><rect x="40" y="20" width="20" height="20"/><rect x="80" y="20" width="20" height="20"/><rect x="120" y="20" width="20" height="20"/>
      <rect x="20" y="40" width="20" height="20"/><rect x="60" y="40" width="20" height="20"/><rect x="100" y="40" width="20" height="20"/><rect x="140" y="40" width="20" height="20"/>
      <rect x="0" y="60" width="20" height="20"/><rect x="40" y="60" width="20" height="20"/><rect x="80" y="60" width="20" height="20"/><rect x="120" y="60" width="20" height="20"/>
      <rect x="20" y="80" width="20" height="20"/><rect x="60" y="80" width="20" height="20"/><rect x="100" y="80" width="20" height="20"/><rect x="140" y="80" width="20" height="20"/>
      <rect x="0" y="100" width="20" height="20"/><rect x="40" y="100" width="20" height="20"/><rect x="80" y="100" width="20" height="20"/><rect x="120" y="100" width="20" height="20"/>
      <rect x="20" y="120" width="20" height="20"/><rect x="60" y="120" width="20" height="20"/><rect x="100" y="120" width="20" height="20"/><rect x="140" y="120" width="20" height="20"/>
      <rect x="0" y="140" width="20" height="20"/><rect x="40" y="140" width="20" height="20"/><rect x="80" y="140" width="20" height="20"/><rect x="120" y="140" width="20" height="20"/>
    </g>
    <text x="130" y="16" text-anchor="middle" font-size="16">♚</text>
    <text x="110" y="36" text-anchor="middle" font-size="15">♟</text>
    <text x="130" y="36" text-anchor="middle" font-size="15">♟</text>
    <text x="150" y="36" text-anchor="middle" font-size="15">♟</text>
    <text x="10" y="156" text-anchor="middle" font-size="16">♖</text>
    <text x="130" y="156" text-anchor="middle" font-size="16">♔</text>
    <line x1="10" y1="142" x2="10" y2="18" stroke="#1f7a3f" stroke-width="3" marker-end="url(#ah)"/>
  </svg>
  <div class="info">
    <div><strong>Model only sees:</strong><br><code>6k1/5ppp/8/8/8/8/8/R5K1 w</code></div>
    <div class="good"><strong>✓ Winning Move: Ra8#</strong><br>Black's own pawns trap the king on the 8th rank. Weak models hallucinate blocking pieces or play illegal moves.</div>
  </div>
</div>
</body></html>
```"""
            },
            {
                "kicker": "Real Problem",
                "title": "Novel 2200+ Elo multi-move tactical sacrifices",
                "markdown": """Epoch AI programmatically generates **novel tactical positions** never seen in Lichess/Chess.com training dumps — forcing models to calculate 4-ply pins, forks, and sacrifices cleanly in working memory."""
            },
            {
                "kicker": "How It's Graded",
                "title": "Stockfish-verified exact best move",
                "markdown": """Binary exact match verified by Stockfish. Even one hallucinated square or illegal move scores zero."""
            },
        ],
    },
    {
        "slug": "furniture-assembly",
        "name": "Furniture Assembly",
        "short_name": "Furniture Bench",
        "category": "Games & Spatial",
        "csv_file": "furniture_assembly.csv",
        "model_col": "Model version",
        "score_col": "mean_score",
        "org_col": "Organization",
        "date_col": "Release date",
        "scale": 100.0,
        "unit": "%",
        "precision": 1,
        "maintainer": "Epoch AI",
        "url": "https://epoch.ai/benchmarks",
        "plain_english": "3D spatial & physical assembly planning: fit parts together in the right order without impossible collisions.",
        "slides": [
            {
                "kicker": "The Big Idea",
                "title": "IKEA-style 3D spatial reasoning for AI",
                "markdown": """Physical geometry is one of the biggest gaps between text LLMs and robotics. **Furniture Assembly** tests whether a model can plan **3D rotations, connectors, and assembly order** without collisions."""
            },
            {
                "kicker": "Toy Example",
                "title": "Don't glue the box shut before adding the shelf",
                "markdown": """```mermaid
flowchart LR
  A["1. Attach Base + 3 Walls"] --> B["2. Slide Interior Shelf<br/>into Side Grooves"] --> C["3. Close 4th Wall + Top Lid"]
```

- **✗ Typical failure:** Attaches all 4 walls and the top lid first, making it physically impossible to insert the shelf!"""
            },
            {
                "kicker": "Real Problem",
                "title": "Multi-part 3D coordinate & rotation constraints",
                "markdown": """Given symbolic part specs, screw holes, and orientation axes, the model outputs exact step-by-step placements where every piece must clear all already-installed panels."""
            },
            {
                "kicker": "How It's Graded",
                "title": "Programmatic 3D collision & constraint verifier",
                "markdown": """A deterministic geometry engine replays the model's assembly sequence and checks every joint, rotation, and collision automatically."""
            },
        ],
    },
]

# Also provide fallback slides for any remaining catalog entries if extended later
DEFAULT_SLIDE_FALLBACK = []
