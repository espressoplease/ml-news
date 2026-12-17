*From [ML News](https://mlnews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs. Ask your agent: "sdoc me a ..."*

# Fish Audio Turn Detection — Simple Visual Explainer

~~~slide
@extends cover
#eyebrow: ML NEWS · PAPER EXPLAINER
#title: When Should a Voice AI Speak?
#subtitle: Streaming turn detection that separates real pauses from "mm-hmm" and noise
#meta: Yifan Cheng et al. · arXiv:2612.21921 · 5-slide visual guide
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | In ML, **Turn Detection** tells a voice agent when to talk or wait
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | A voice pipeline needs to judge conversational cues — words, tone, and who is currently speaking.

r 1.2 3.5 3.6 2.2 #mic stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Live User Audio**

  Words, tone & pauses
r 6.2 3.5 3.8 2.2 #td fill=#f1f5f9 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Turn Detector**

  Reads semantics + context
r 11.4 3.5 3.6 2.2 #act fill=#172038 color=#ffffff align=center valign=center |
  **Bot Action**

  Speak, wait, or stop

a @mic.right @td.left stroke=#64748b strokeWidth=0.03
a @td.right @act.left stroke=#172038 strokeWidth=0.04

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Used in modular voice-agent pipelines so conversations feel natural instead of robotic.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | The catch: **real human speech is full of traps for naive timers**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Simple silence thresholds cannot tell thinking pauses, polite nods, and nearby chatter apart.

r 1.2 3.1 4.4 1.2 #p1 fill=#f8fafc stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Mid-sentence pause** ("I want to...")
r 1.2 4.6 4.4 1.2 #p2 fill=#f8fafc stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Backchannel** ("mm-hmm" while bot talks)
r 1.2 6.1 4.4 1.2 #p3 fill=#f8fafc stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **TV or nearby voice** in background

r 7.2 3.1 7.6 1.2 #f1 fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center | **Cuts user off** before thought is done
r 7.2 4.6 7.6 1.2 #f2 fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center | **False barge-in** stops helpful reply
r 7.2 6.1 7.6 1.2 #f3 fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center | **Hijacks the turn** on background sound

a @p1.right @f1.left stroke=#dc2626 strokeWidth=0.03
a @p2.right @f2.left stroke=#dc2626 strokeWidth=0.03
a @p3.right @f3.left stroke=#dc2626 strokeWidth=0.03

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Knowing whether to yield or hold the floor depends on meaning, prosody, and bot playback state.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | This paper's twist: **predict a turn token every 320 ms chunk**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Fish Audio ATD pairs a causal audio encoder with a 4B hybrid LLM to decide in one forward pass.

r 1.0 3.4 3.8 2.4 #s1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **1. 320 ms Chunk**

  Audio + binary bot-speaking state
r 5.8 3.4 4.4 2.4 #s2 fill=#2563eb color=#ffffff align=center valign=center |
  **2. Single Pass**

  4B hybrid LLM outputs turn token
r 11.2 3.4 3.8 2.4 #s3 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **3. Smart Floor**

  Drafts replies, ignores "mm-hmm" & noise

a @s1.right @s2.left stroke=#64748b strokeWidth=0.03
a @s2.right @s3.left stroke=#2563eb strokeWidth=0.04

r 1.0 6.6 14.0 0.9 fill=#f0fdf4 stroke=#bbf7d0 strokeWidth=0.02 align=center valign=center | **On 1× H200:** **7.5 ms** median chunk latency · **53.3 ms** p99 across **640 concurrent** sessions

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Multilingual open-weight release: huggingface.co/fishaudio/realtime1-mini-atd.
~~~

~~~slide
@extends closing
#lead: Good voice AI isn't just fast speech — it's knowing when to stay quiet and let you finish.
#contact: Read the paper: https://arxiv.org/abs/2612.21921 · More on https://mlnews.fyi
~~~

[← Back to ML News (mlnews.fyi)](https://mlnews.fyi) · [Read the original paper (arXiv:2612.21921)](https://arxiv.org/abs/2612.21921)
