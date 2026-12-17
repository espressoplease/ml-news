*From [ML News](https://mlnews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs. Ask your agent: "sdoc me a ..."*

# More Agents, More Echo — Simple Visual Explainer

~~~slide
@extends cover
#eyebrow: ML NEWS · PAPER EXPLAINER
#title: More Agents, More Echo
#subtitle: Why AI agent teams drown out the one agent who knows the answer
#meta: Enhao Huang et al. · arXiv:2612.24280 · 5-slide visual guide
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | In ML, there is a pattern called **Multi-Agent Debate**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Teams run several AI agents on the same task so they can share clues and vote.

r 1.2 3.4 3.2 1.2 #a1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Agent A**
r 1.2 5.0 3.2 1.2 #a2 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Agent B**
r 1.2 6.6 3.2 1.2 #a3 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Agent C**

r 6.4 4.8 3.6 1.6 #chat fill=#f1f5f9 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Group Chat**
r 11.6 4.8 3.2 1.6 #ans fill=#172038 color=#ffffff align=center valign=center | **Final Answer**

a @a1.right @chat.left stroke=#64748b strokeWidth=0.03
a @a2.right @chat.left stroke=#64748b strokeWidth=0.03
a @a3.right @chat.left stroke=#64748b strokeWidth=0.03
a @chat.right @ans.left stroke=#172038 strokeWidth=0.04

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Used when one model might miss something and you hope many heads beat one.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | The catch: **shared clues echo, unique clues vanish**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Every agent repeats what everyone already knows — drowning out the 1 hidden fact.

r 1.2 3.1 4.2 1.2 #e1 fill=#f8fafc stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Agent A:** Clue X + Clue Y
r 1.2 4.6 4.2 1.2 #e2 fill=#f8fafc stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Agent B:** Clue X + Clue Y
r 1.2 6.1 4.2 1.2 #e3 fill=#15803d color=#ffffff align=center valign=center | **Agent C:** Clue X + **Hidden Z**

r 7.2 3.3 7.6 1.4 #loud fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center | **Clue X repeated 3×** → feels overwhelming
r 7.2 5.4 7.6 1.4 #quiet stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Hidden Z said 1×** → ignored by the group

a @e1.right @loud.left stroke=#dc2626 strokeWidth=0.03
a @e2.right @loud.left stroke=#dc2626 strokeWidth=0.03
a @e3.right @quiet.left stroke=#15803d strokeWidth=0.03

r 1 8.0 14 0.5 text=caption color=#64748b align=left | Add more agents and the echo gets louder: with 17 Gemma agents, default accuracy drops to 10.2%.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | This paper's twist: **8-byte fact fingerprints**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Before talking, agents share tiny hashes so each fact is only sent to who lacks it.

r 1.0 3.5 3.8 2.4 #s1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **1. Hash Facts**

  Each agent sends tiny 8-byte IDs
r 5.8 3.5 4.4 2.4 #s2 fill=#2563eb color=#ffffff align=center valign=center |
  **2. Diff Holdings**

  Only send clues someone else lacks
r 11.2 3.5 3.8 2.4 #s3 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **3. Decide Once**

  Every clue counts once — zero echo

a @s1.right @s2.left stroke=#64748b strokeWidth=0.03
a @s2.right @s3.left stroke=#2563eb strokeWidth=0.04

r 1.0 6.7 14.0 0.9 fill=#f0fdf4 stroke=#bbf7d0 strokeWidth=0.02 align=center valign=center | **Result:** Qwen3.6-Plus jumps **20.7% → 96.6%** · 17 Gemma agents stay **>91%** (using fewer tokens)

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Needs zero retraining and works with any multi-agent prompt or orchestrator setup.
~~~

~~~slide
@extends closing
#lead: More agents only help if they stop repeating what everyone already knows.
#contact: Read the paper: https://arxiv.org/abs/2612.24280 · More on https://mlnews.fyi
~~~

[← Back to ML News (mlnews.fyi)](https://mlnews.fyi) · [Read the original paper (arXiv:2612.24280)](https://arxiv.org/abs/2612.24280)
