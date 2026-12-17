*From [ML News](https://mlnews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs. Ask your agent: "sdoc me a ..."*

# Words as Coordinates — Simple Visual Explainer

~~~slide
@extends cover
#eyebrow: ML NEWS · PAPER EXPLAINER
#title: Words as Coordinates
#subtitle: Replacing expensive Sparse Autoencoders with direct word-swap directions
#meta: Kaixiang Shu · arXiv:2612.09835 · 5-slide visual guide
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | In ML, interpretability maps **Hidden States** to concepts
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Inside an LLM, every layer blends thousands of ideas into one dense vector of numbers.

r 1.2 3.5 3.4 2.2 #in stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Input Text**

  "The king ruled..."
r 6.3 3.5 3.4 2.2 #vec fill=#f1f5f9 stroke=#94a3b8 strokeWidth=0.02 align=center valign=center |
  **Layer Vector**

  [0.42, -1.1, 0.88...]
r 11.4 3.5 3.4 2.2 #feat fill=#172038 color=#ffffff align=center valign=center |
  **Named Concepts**

  "royalty", "male", "past"

a @in.right @vec.left stroke=#64748b strokeWidth=0.03
a @vec.right @feat.left stroke=#172038 strokeWidth=0.04

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Used when researchers want to inspect what a model is thinking or steer its behavior safely.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | The catch: **Sparse Autoencoders (SAEs)** are slow and unlabeled
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Standard SAEs must train millions of anonymous features — then pay another LLM to guess names.

r 1.2 3.3 4.2 1.8 #t1 fill=#f8fafc stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **1. Train Big SAE**

  Billions of tokens on GPUs
r 6.0 3.3 4.2 1.8 #t2 fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center |
  **2. Mystery IDs**

  Feature #48,291 = ???
r 10.8 3.3 4.2 1.8 #t3 fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center |
  **3. Guess Labels**

  Ask an LLM to explain each

a @t1.right @t2.left stroke=#dc2626 strokeWidth=0.03
a @t2.right @t3.left stroke=#dc2626 strokeWidth=0.03

r 1.2 6.0 13.8 1.2 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | Training + auto-labeling costs massive compute, and feature names are still post-hoc guesses.

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Every time the base model changes or you inspect a new layer, you have to train a brand-new SAE.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | This paper's twist: **Counterfactual Lexical Bases (CLB)**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Swap one word in real text, measure the vector shift, and use that named shift directly.

r 1.0 3.5 3.8 2.4 #s1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **1. Swap One Word**

  Run forward passes only
r 5.8 3.5 4.4 2.4 #s2 fill=#2563eb color=#ffffff align=center valign=center |
  **2. Average Shifts**

  Group by word + role → named axis
r 11.2 3.5 3.8 2.4 #s3 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **3. Decompose Text**

  Sparse signed word coordinates

a @s1.right @s2.left stroke=#64748b strokeWidth=0.03
a @s2.right @s3.left stroke=#2563eb strokeWidth=0.04

r 1.0 6.7 14.0 0.9 fill=#f0fdf4 stroke=#bbf7d0 strokeWidth=0.02 align=center valign=center | **Result:** Beats Gemma Scope & Llama Scope in **581 / 600** checks using **0.003%** of the tokens
r 1 8.1 14 0.5 text=caption color=#64748b align=left | Zero gradient training and zero post-hoc LLM labeling; full-code swaps match 78.7%–82.3% of flips at >99.6% precision.
~~~

~~~slide
@extends closing
#lead: You don't need to train a giant dictionary to read an LLM — word swaps already give you named coordinates.
#contact: Read the paper: https://arxiv.org/abs/2612.09835 · More on https://mlnews.fyi
~~~

[← Back to ML News (mlnews.fyi)](https://mlnews.fyi) · [Read the original paper (arXiv:2612.09835)](https://arxiv.org/abs/2612.09835)
