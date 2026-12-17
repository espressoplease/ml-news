*From [ML News](https://mlnews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs. Ask your agent: "sdoc me a ..."*

# Estimating LLM Serving Latency — Simple Visual Explainer

~~~slide
@extends cover
#eyebrow: ML NEWS · PAPER EXPLAINER
#title: Guessing LLM Speed Before You Rent GPUs
#subtitle: Why latency predictors break on new GPU counts — and how one short run fixes them
#meta: Yasmin Moslem & John D. Kelleher · arXiv:2612.25078 · 5-slide visual guide
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | In ML, **Roofline Models** estimate LLM speed from hardware specs
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Teams predict time per output token (TPOT) by combining theoretical GPU limits with learned adjustments.

r 1.2 3.5 3.6 2.2 #spec stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **GPU + Model Specs**

  Memory bandwidth & FLOPs
r 6.2 3.5 3.8 2.2 #roof fill=#f1f5f9 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Roofline + ML Fit**

  Bound adjusted by past runs
r 11.4 3.5 3.6 2.2 #tpot fill=#172038 color=#ffffff align=center valign=center |
  **Predicted TPOT**

  Milliseconds per token

a @spec.right @roof.left stroke=#64748b strokeWidth=0.03
a @roof.right @tpot.left stroke=#172038 strokeWidth=0.04

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Used when choosing GPUs for a new model before running expensive benchmarks on every chip.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | The catch: **raw hardware bounds and cluster fits miss small GPUs**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Training on big 4–8 GPU clusters (InferenceX) fails when deployed on tight 1–2 GPU setups.

r 1.2 3.2 4.6 1.7 #raw fill=#f8fafc stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Uncalibrated Roofline**

  Specs alone ignore real overheads
r 1.2 5.4 4.6 1.7 #ix fill=#f8fafc stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Trained on 3,286 InferenceX Runs**

  Mostly 4–8 GPUs, far below bound

r 7.4 3.2 7.4 1.7 #err1 fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center |
  **68.5% median TPOT error**

  Too optimistic near training data (vs 11.7–12.4% ML fit)
r 7.4 5.4 7.4 1.7 #err2 fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center |
  **Overestimates 9 in 10 runs**

  1–2 GPU runs sit much closer to the roofline

a @raw.right @err1.left stroke=#dc2626 strokeWidth=0.03
a @ix.right @err2.left stroke=#dc2626 strokeWidth=0.03

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Out-of-distribution GPU counts shift how close serving runs get to the hardware limit.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | This paper's twist: **rescale the roofline with 1 short GPU run**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Testing 11 GPUs (ServeRoofline-Bench) shows mixing regimes or calibrating once cuts error sharply.

r 1.0 3.4 3.8 2.4 #s1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **1. Compute Bound**

  Start from public GPU & model specs
r 5.8 3.4 4.4 2.4 #s2 fill=#2563eb color=#ffffff align=center valign=center |
  **2. 1 Short Run**

  Measure target GPU once & rescale
r 11.2 3.4 3.8 2.4 #s3 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **3. Predict Blind**

  Accurate TPOT via ServeRoofline

a @s1.right @s2.left stroke=#64748b strokeWidth=0.03
a @s2.right @s3.left stroke=#2563eb strokeWidth=0.04

r 1.0 6.6 14.0 0.9 fill=#f0fdf4 stroke=#bbf7d0 strokeWidth=0.02 align=center valign=center | **Result:** **<7%** speed-prediction error on unseen NVIDIA setups (**21.7–23.3%** on AMD MI350X)

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Even without target runs, adding 530 small-GPU runs cuts unseen-GPU error from 63.0% to 11.5%.
~~~

~~~slide
@extends closing
#lead: One quick calibration run on a new GPU turns rough hardware bounds into <7% latency estimates.
#contact: Read the paper: https://arxiv.org/abs/2612.25078 · More on https://mlnews.fyi
~~~

[← Back to ML News (mlnews.fyi)](https://mlnews.fyi) · [Read the original paper (arXiv:2612.25078)](https://arxiv.org/abs/2612.25078)
