*From [ML News](https://mlnews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs. Ask your agent: "sdoc me a ..."*

# AI Science Navigator — Simple Visual Explainer

~~~slide
@extends cover
#eyebrow: ML NEWS · PAPER EXPLAINER
#title: Where Should AI Help Science Next?
#subtitle: Mapping 24,349 open scientific questions to spot overlooked AI opportunities
#meta: Zhongxiang Sun et al. · arXiv:2612.23625 · 5-slide visual guide
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | In ML, **AI for Science** usually starts after someone picks the problem
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Teams build models for famous tasks (like protein folding), while thousands of quieter bottlenecks sit untouched.

r 1.2 3.5 3.6 2.2 #lit stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Scientific Literature**

  Millions of papers & open questions
r 6.2 3.5 3.8 2.2 #pick fill=#f1f5f9 stroke=#94a3b8 strokeWidth=0.02 align=center valign=center |
  **Manual Picking**

  Ad-hoc choice of target task
r 11.4 3.5 3.6 2.2 #ai fill=#172038 color=#ffffff align=center valign=center |
  **AI Benchmark**

  Models optimize that one task

a @lit.right @pick.left stroke=#64748b strokeWidth=0.03
a @pick.right @ai.left stroke=#172038 strokeWidth=0.04

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Choosing the right scientific target can matter just as much as designing a bigger neural network.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | The catch: **no one maps which problems are actually ready for AI**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Without evidence on data, validation, and existing progress, AI proposals miss real scientific subgoals.

r 1.2 3.2 4.6 1.7 #q1 fill=#f8fafc stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Too Vague**

  Grand goals lack clear data or tests
r 1.2 5.4 4.6 1.7 #q2 fill=#f8fafc stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Already Solved Elsewhere**

  Non-AI methods quietly made progress

r 7.4 3.2 7.4 1.7 #bad1 fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center |
  **Wasted Research Cycles**

  Models train on poorly defined tasks
r 7.4 5.4 7.4 1.7 #bad2 fill=#fef3c7 stroke=#fcd34d strokeWidth=0.02 align=center valign=center |
  **47.2% Had Non-AI Progress**

  Among 5,261 AI-ready gaps with low AI work

a @q1.right @bad1.left stroke=#dc2626 strokeWidth=0.03
a @q2.right @bad2.left stroke=#d97706 strokeWidth=0.03

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Auditing 24,349 records across 24 fields showed most plans first need better learning & validation setups.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | This paper's twist: **AI Science Navigator mines targetable gaps**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | The system scans literature across 24 fields, scores AI readiness, and assembles task-specific evidence.

r 1.0 3.4 3.8 2.4 #s1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **1. Map 24,349 Records**

  Track open questions in 24 fields
r 5.8 3.4 4.4 2.4 #s2 fill=#2563eb color=#ffffff align=center valign=center |
  **2. Check AI Readiness**

  Spot 5,261 data-ready, under-explored gaps
r 11.2 3.4 3.8 2.4 #s3 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **3. Ground Research Plans**

  Feed task evidence into AI proposals

a @s1.right @s2.left stroke=#64748b strokeWidth=0.03
a @s2.right @s3.left stroke=#2563eb strokeWidth=0.04

r 1.0 6.6 14.0 0.9 fill=#f0fdf4 stroke=#bbf7d0 strokeWidth=0.02 align=center valign=center | **Result:** Evidence boosts AI research plan ratings · **4 selected targets** yielded measurable gains

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Turns scientific target selection from guesswork into a repeatable, evidence-backed first step.
~~~

~~~slide
@extends closing
#lead: Before building the next AI scientist, map which scientific subgoals are actually ready for AI.
#contact: Read the paper: https://arxiv.org/abs/2612.23625 · More on https://mlnews.fyi
~~~

[← Back to ML News (mlnews.fyi)](https://mlnews.fyi) · [Read the original paper (arXiv:2612.23625)](https://arxiv.org/abs/2612.23625)
