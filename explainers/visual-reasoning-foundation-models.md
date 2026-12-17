*From [ML News](https://mlnews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs. Ask your agent: "sdoc me a ..."*

# Visual Reasoning in Foundation Models — Simple Visual Explainer

~~~slide
@extends cover
#eyebrow: ML NEWS · PAPER EXPLAINER
#title: Visual Reasoning: Look Closer or Think Longer?
#subtitle: Framing multimodal reasoning as active decisions over what to inspect, keep, and answer
#meta: Xu Lin et al. · arXiv:2612.20089 · 5-slide visual guide
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | In ML, visual reasoning is **deciding when to look vs. think**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Under a fixed compute budget, a vision-language model makes three sequential choices.

r 1.2 3.4 3.6 2.4 #obs stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **1. What to Observe**

  Zoom in or pick frames
cyl 6.2 3.3 3.6 2.6 #ret fill=#f1f5f9 stroke=#94a3b8 strokeWidth=0.02 align=center valign=center |
  **2. What to Retain**

  Bounded visual memory
r 11.2 3.4 3.6 2.4 #ans fill=#172038 color=#ffffff align=center valign=center |
  **3. When to Answer**

  Stop thinking & commit

a @obs.right @ret.left stroke=#64748b strokeWidth=0.03
a @ret.right @ans.left stroke=#172038 strokeWidth=0.04

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Used when models read dense charts, videos, or multi-step scenes where reading every pixel is too costly.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | The catch: **more reasoning steps can actually hurt accuracy**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Training signals reward text shortcuts while compressed memory quietly drops fine image details.

r 1.2 3.2 4.6 1.3 #c1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Text Shortcuts:** Guess from wording, skip image
r 1.2 4.8 4.6 1.3 #c2 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Memory Decay:** Forgets fine chart & crop details
r 1.2 6.4 4.6 1.3 #c3 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Unfair Evals:** Compare methods at unequal compute

r 7.8 4.2 7.0 2.3 #bad fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center |
  **Extra Thinking Without Fresh Evidence**

  Amplifies early misreads instead of fixing them

a @c1.right @bad.left stroke=#dc2626 strokeWidth=0.03
a @c2.right @bad.left stroke=#dc2626 strokeWidth=0.03
a @c3.right @bad.left stroke=#dc2626 strokeWidth=0.03

r 1 8.1 14 0.5 text=caption color=#64748b align=left | When a model misreads a chart legend, more text-only chain-of-thought just rationalizes the wrong number.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | This paper's roadmap: **test visual sensitivity under matched budgets**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Across 48 foundational works, 991 preprints, and 127 repos, the authors unify 5 research areas.

r 1.0 3.4 4.0 2.5 #s1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Unify 5 Areas**

  Training, latent, agentic, video, efficiency
r 6.0 3.4 4.0 2.5 #s2 fill=#15803d color=#ffffff align=center valign=center |
  **Swap Visual Evidence**

  Keep question fixed, change image across 20 evals
r 11.0 3.4 4.0 2.5 #s3 fill=#f0fdf4 stroke=#bbf7d0 strokeWidth=0.02 align=center valign=center |
  **Match Compute Budgets**

  6 open questions for 2026–2028+

a @s1.right @s2.left stroke=#64748b strokeWidth=0.03
a @s2.right @s3.left stroke=#15803d strokeWidth=0.04

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Proves whether a model truly uses visual evidence — and when adaptive compute beats a fixed policy.
~~~

~~~slide
@extends closing
#lead: Smarter visual reasoning isn't just thinking longer — it's knowing when to look again.
#contact: Read the paper: https://arxiv.org/abs/2612.20089 · More on https://mlnews.fyi
~~~

[← Back to ML News (mlnews.fyi)](https://mlnews.fyi) · [Read the original paper (arXiv:2612.20089)](https://arxiv.org/abs/2612.20089)
