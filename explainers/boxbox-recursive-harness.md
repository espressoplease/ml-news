*From [ML News](https://mlnews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs. Ask your agent: "sdoc me a ..."*

# BOXBOX — Simple Visual Explainer

~~~slide
@extends cover
#eyebrow: ML NEWS · PAPER EXPLAINER
#title: BOXBOX: Self-Upgrading Agent Harnesses
#subtitle: Letting coding agents rewrite and hot-reload their own tools mid-task
#meta: Yuhao Tan et al. · arXiv:2611.09218 · 5-slide visual guide
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | In ML, coding agents run inside an **Agent Harness**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | A harness wraps the LLM with prompts, tools, memory rules, and loop logic to solve big tasks.

r 1.2 3.5 3.4 2.2 #llm stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Base LLM**

  Generates code & edits
r 6.3 3.5 3.4 2.2 #har fill=#f1f5f9 stroke=#94a3b8 strokeWidth=0.02 align=center valign=center |
  **Agent Harness**

  Prompts, tools, memory
r 11.4 3.5 3.4 2.2 #repo fill=#172038 color=#ffffff align=center valign=center |
  **Codebase**

  Builds, tests, profiles

a @llm.right @har.left stroke=#64748b strokeWidth=0.03
a @har.right @repo.left stroke=#172038 strokeWidth=0.04

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Used when agents optimize whole repositories over hours rather than answering a single prompt.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | The catch: **frozen harnesses stall** when bottlenecks appear
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | A static prompt or toolset can't adapt mid-run — and offline tuning only helps tomorrow's job.

r 1.2 3.3 4.2 1.8 #run fill=#f8fafc stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **4-Hour Task**

  Agent hits a workflow wall
r 6.0 3.3 4.2 1.8 #lock fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center |
  **Frozen Harness**

  Cannot fix its own tools
r 10.8 3.3 4.2 1.8 #off fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center |
  **Offline Tuning**

  Only updates after task ends

a @run.right @lock.left stroke=#dc2626 strokeWidth=0.03
a @lock.right @off.left stroke=#dc2626 strokeWidth=0.03

r 1.2 6.0 13.8 1.2 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | Without live adaptation, agents keep repeating clumsy search, profiling, or edit loops for hours.

r 1 8.1 14 0.5 text=caption color=#64748b align=left | On PerfRace, offline harness evolution scored 1.28× speedup vs. 1.44× for a frozen baseline.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | This paper's twist: **Recursive Kernel Hot-Reload**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | When stuck, BOXBOX edits its own harness and swaps it in live without losing terminal state.

r 1.0 3.5 3.8 2.4 #s1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **1. Spot Bottleneck**

  Rewrite rules, tools, memory
r 5.8 3.5 4.4 2.4 #s2 fill=#2563eb color=#ffffff align=center valign=center |
  **2. Hot-Reload Live**

  Keep shell, files & trajectory
r 11.2 3.5 3.8 2.4 #s3 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **3. Validate or Rollback**

  Auto-revert if checks fail

a @s1.right @s2.left stroke=#64748b strokeWidth=0.03
a @s2.right @s3.left stroke=#2563eb strokeWidth=0.04

r 1.0 6.7 14.0 0.9 fill=#f0fdf4 stroke=#bbf7d0 strokeWidth=0.02 align=center valign=center | **Result:** **1.70×** Speedup@4h on 100 PerfRace tasks (vs. 1.54× scaling, 1.44× frozen)
r 1 8.1 14 0.5 text=caption color=#64748b align=left | Kernel-managed state persistence turns mid-run self-improvement into a safe, reversible loop.
~~~

~~~slide
@extends closing
#lead: Long-horizon agents go further when they can safely upgrade their own harness while running.
#contact: Read the paper: https://arxiv.org/abs/2611.09218 · More on https://mlnews.fyi
~~~

[← Back to ML News (mlnews.fyi)](https://mlnews.fyi) · [Read the original paper (arXiv:2611.09218)](https://arxiv.org/abs/2611.09218)
