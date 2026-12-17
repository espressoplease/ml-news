*From [ML News](https://mlnews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs. Ask your agent: "sdoc me a ..."*

# TileStream — Simple Visual Explainer

~~~slide
@extends cover
#eyebrow: ML NEWS · PAPER EXPLAINER
#title: TileStream: Codec-Guided Video AI
#subtitle: Shrinking video tokens by letting compression bitcost merge still patches
#meta: Kaichen Zhang et al. · arXiv:2612.24502 · 5-slide visual guide
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | In ML, **Dense Frame Tokenization** turns every video frame into a grid
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Vision-language models slice every sampled frame into fixed patches so an LLM can read video over time.

r 1.2 3.5 3.6 2.2 #vid stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Video + Audio**

  Offline clip or live stream
r 6.2 3.5 3.8 2.2 #tok fill=#f1f5f9 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Fixed Patch Grid**

  Same token budget everywhere
r 11.4 3.5 3.6 2.2 #llm fill=#172038 color=#ffffff align=center valign=center |
  **Omni VLM**

  Answers or speaks back

a @vid.right @tok.left stroke=#64748b strokeWidth=0.03
a @tok.right @llm.left stroke=#172038 strokeWidth=0.04

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Used when you want one multimodal model to understand long videos or chat in real time.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | The catch: **dense grids cost too much, prior codec tricks drop regions**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Long videos choke on token counts, while existing codec shortcuts either skip patches or add extra encoders.

r 1.2 3.2 4.6 1.7 #dense fill=#f8fafc stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Dense Tokens**

  Wastes tokens on still walls & sky
r 1.2 5.4 4.6 1.7 #codec fill=#f8fafc stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Old Codec Methods**

  Drop patches or add motion encoders

r 7.4 3.2 7.4 1.7 #slow fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center |
  **Slow first response**

  10.50 s time-to-first-token on 256 frames
r 7.4 5.4 7.4 1.7 #gap fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center |
  **Missing context or extra stages**

  Blind spots and complex alignment training

a @dense.right @slow.left stroke=#dc2626 strokeWidth=0.03
a @codec.right @gap.left stroke=#dc2626 strokeWidth=0.03

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Streaming video needs full-frame coverage and fast response without bolting on separate motion models.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | This paper's twist: **merge predictable tiles using codec bitcost**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | TileStream keeps every pixel covered, reuses Qwen3.5-9B's vision encoder, and interleaves 1s causal windows.

r 1.0 3.4 3.8 2.4 #s1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **1. Read Bitcost**

  Video codec flags still vs busy zones
r 5.8 3.4 4.4 2.4 #s2 fill=#2563eb color=#ffffff align=center valign=center |
  **2. Adaptive Tiles**

  Coarse tiles for still; fine tiles for action
r 11.2 3.4 3.8 2.4 #s3 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **3. 1s Omni Windows**

  Tiles + audio + text in one causal stream

a @s1.right @s2.left stroke=#64748b strokeWidth=0.03
a @s2.right @s3.left stroke=#2563eb strokeWidth=0.04

r 1.0 6.6 14.0 0.9 fill=#f0fdf4 stroke=#bbf7d0 strokeWidth=0.02 align=center valign=center | **Result:** **2.5–3.5× fewer** tokens · first-reply wait **10.50 s → 3.51 s** · **57.51** StreamingBench (+9.28)

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Single ~10.2B-token post-training stage hits 63.08 on OVO-Bench and +4.28 pts on Video-MME-v2.
~~~

~~~slide
@extends closing
#lead: Let the video codec tell your vision model which parts of the frame deserve extra tokens.
#contact: Read the paper: https://arxiv.org/abs/2612.24502 · More on https://mlnews.fyi
~~~

[← Back to ML News (mlnews.fyi)](https://mlnews.fyi) · [Read the original paper (arXiv:2612.24502)](https://arxiv.org/abs/2612.24502)
