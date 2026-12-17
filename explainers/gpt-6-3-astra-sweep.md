*From [ML News](https://mlnews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs. Ask your agent: "sdoc me a ..."*

# GPT-6.3 Astra Takes #1 Across ECI, CursorBench & Chess Puzzles — Plain-English Explainer

> **TL;DR:** On December 11, 2026, OpenAI's **GPT-6.3 Astra** moved into #1 across three tracked benchmarks on ML News — **Epoch Index (ECI)** (`175.1`, `+3.0`), **CursorBench** (`67.7%`, `+2.3 pts`), and **Chess Puzzles** (`85.0%`, `+2.0 pts`) — while costing `$11.36/task` on CursorBench and `$16.00/1M` blended on OpenRouter.

## What Actually Changed?

| Benchmark | What It Tests | GPT-6.3 Astra | Previous #1 | Gain | Eval Telemetry |
| :--- | :--- | ---: | :--- | ---: | :--- |
| **Epoch Index (ECI)** | Overall composite capability | **175.1** | Claude Fable 5.2 (172.1) | **+3.0** | 272 models tracked |
| **CursorBench** | Multi-file IDE coding | **67.7%** | Gemini 4 Neon (65.4%) | **+2.3 pts** | `$11.36/task` · 57K tok · 86 steps |
| **Chess Puzzles** | Deep tactical calculation | **85.0%** | Gemini 4 Neon (83.0%) | **+2.0 pts** | 114 models tracked |

## Why This Matters in Plain English

```mermaid
flowchart LR
  A["Hard Frontier Reasoning<br/>(GPT-6.3 Astra, Claude Fable 5.2)"] -->|"67% of OpenRouter Spend"| B["High-value multi-file coding &<br/>architecture tasks ($10-$16/1M)"]
  C["High-Volume Open Execution<br/>(DeepSeek V4.1 Flash, Muse Ember 1.1)"] -->|"71% of OpenRouter Tokens"| D["Automated agent loops, batch runs &<br/>subtasks ($0.14-$0.40/1M)"]
```

1. **Higher accuracy, fewer tokens per task:** On CursorBench, GPT-6.3 Astra solved `67.7%` of real multi-file IDE tasks using **57K tokens / 86 steps** (`$11.36/task`), compared to Gemini 4 Neon's **136K tokens / 73 steps** (`$10.67/task`) — nearly the same per-task cost despite a much higher per-token list price (`$16/1M` blended), because it spent fewer tokens wandering.
2. **The OpenRouter barbell is widening:** While frontier proprietary models lead composite evals and capture the bulk of **spend** (Anthropic `46%` + OpenAI `21%`), open-weight execution models dominate raw **token volume** — DeepSeek alone drives `53%` of weekly OpenRouter tokens (`126.6T/week` across its top 3 models) and overall open-weight traffic sits at `71%` of tokens.
3. **Practical takeaway for teams:** Pair a frontier model (GPT-6.3 Astra, Claude Fable 5.2, or Gemini 4 Neon) for hard planning and final multi-file reviews with a fast `$0.14/1M` model (DeepSeek V4.1 Flash 1214 or Muse Ember 1.1) for high-volume tool calls and inner-loop execution.

---
*Auto-generated explainer for [mlnews.fyi](https://mlnews.fyi) using live Epoch AI and OpenRouter telemetry.*

[← Back to ML News (mlnews.fyi)](https://mlnews.fyi)
