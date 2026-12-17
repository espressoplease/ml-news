*From [ML News](https://mlnews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs. Ask your agent: "sdoc me a ..."*

# InferGen — Simple Visual Explainer

~~~slide
@extends cover
#eyebrow: ML NEWS · PAPER EXPLAINER
#title: Any PyTorch Model → Fast LLM Inference
#subtitle: Why new AI architectures are slow at launch — and how InferGen compiles them in 30s
#meta: Ting Sun et al. · arXiv:2612.18018 · 5-slide visual guide
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | In ML, **Training Code** and **Serving Code** work differently
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Training reads the whole text at once; serving writes 1 new token at a time using cached state.

r 1.2 3.3 6.1 2.8 #tr stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **PyTorch Training Code**

  Recomputes all tokens together. Easy to write — slow to chat with.
r 8.5 3.3 6.3 2.8 #sv fill=#172038 color=#ffffff align=center valign=center |
  **Fast Serving Engine (vLLM / SGLang)**

  Reuses KV cache, computes 1 new token. Blazing fast — hand-written per model.

a @tr.right @sv.left stroke=#64748b strokeWidth=0.04

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Every time a lab invents a new architecture, engineers spend weeks hand-porting it into vLLM or SGLang.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | This paper's twist: **InferGen auto-compiles PyTorch in <30s**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Researchers built a compiler that reads plain PyTorch and derives fast cached decoding automatically.

r 1.0 3.4 3.8 2.4 #in stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Unmodified PyTorch**

  Original training code
r 5.8 3.4 4.4 2.4 #ig fill=#2563eb color=#ffffff align=center valign=center |
  **InferGen Compiler**

  Auto incremental steps + KV cache
r 11.2 3.4 3.8 2.4 #out stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **vLLM / SGLang**

  Runs natively at full speed

a @in.right @ig.left stroke=#64748b strokeWidth=0.03
a @ig.right @out.left stroke=#2563eb strokeWidth=0.04

r 1.0 6.6 14.0 0.9 fill=#f0fdf4 stroke=#bbf7d0 strokeWidth=0.02 align=center valign=center | **Zero model edits:** compiles 9 diverse architectures in **under 30 seconds**

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Works on standard Transformers AND hybrid architectures (like LFM2) with no hand-tuned engine code.
~~~

~~~slide
@extends metric
#metric: 789×
#context: Faster than compiled PyTorch on unsupported models — and 1.00× native vLLM speed on supported ones
~~~

~~~slide
@extends closing
#lead: Write a model once in plain PyTorch; let a compiler turn it into production serving code.
#contact: Read the paper: https://arxiv.org/abs/2612.18018 · More on https://mlnews.fyi
~~~

[← Back to ML News (mlnews.fyi)](https://mlnews.fyi) · [Read the original paper (arXiv:2612.18018)](https://arxiv.org/abs/2612.18018)
