*From [ML News](https://mlnews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs. Ask your agent: "sdoc me a ..."*

# From States to Transitions (DRAWAM) — Simple Visual Explainer

~~~slide
@extends cover
#eyebrow: ML NEWS · PAPER EXPLAINER
#title: From States to Transitions
#subtitle: Teaching robot policies to copy what changed — not the background room
#meta: Zhihao Xie et al. · arXiv:2612.24271 · 5-slide visual guide
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | In ML, **World-Action Models** teach robots by predicting the future
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Researchers adapt pretrained video generators so a robot policy sees how its actions change a scene.

r 1.2 3.4 3.4 1.6 #obs stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Current Frame**

  Camera view of task
r 1.2 5.4 3.4 1.6 #act stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Robot Action**

  Arm + gripper command
r 6.2 4.3 3.8 1.8 #wam fill=#f1f5f9 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **World-Action Model**

  Adapted video generator
r 11.4 4.3 3.6 1.8 #fut fill=#172038 color=#ffffff align=center valign=center |
  **Next State + Plan**

  Predicts future & move

a @obs.right @wam.left stroke=#64748b strokeWidth=0.03
a @act.right @wam.left stroke=#64748b strokeWidth=0.03
a @wam.right @fut.left stroke=#172038 strokeWidth=0.04

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Used when you want a robot to borrow physical common sense from large video models.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | The catch: **predicting states drags along background clutter**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Both raw pixels and static features keep scene appearance that has nothing to do with the action.

r 1.2 3.2 4.6 1.7 #px fill=#f8fafc stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Pixel Prediction**

  Reconstructs table, lighting & textures
r 1.2 5.4 4.6 1.7 #st fill=#f8fafc stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Static Features**

  Semantic / geometric snapshots still keep scenery

r 7.4 3.2 7.4 1.7 #fail fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center |
  **Brittle in new rooms**

  Action signal gets mixed with irrelevant visuals
r 7.4 5.4 7.4 1.7 #goal fill=#f0fdf4 stroke=#bbf7d0 strokeWidth=0.02 align=center valign=center |
  **What the robot actually needs**

  Pure **dynamics**: how the action moves objects

a @px.right @fail.left stroke=#dc2626 strokeWidth=0.03
a @st.right @fail.left stroke=#dc2626 strokeWidth=0.03

r 1 8.1 14 0.5 text=caption color=#64748b align=left | When lighting, backgrounds, or viewpoints shift out-of-distribution, state-aligned policies stumble.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | This paper's twist: **DRAWAM aligns on transitions, not states**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Instead of copying raw pixels, a helper model (UniLAM) extracts only what moved between frames.

r 1.0 3.4 3.8 2.4 #s1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **1. Action Queries**

  Learnable tokens read the policy state
r 5.8 3.4 4.4 2.4 #s2 fill=#2563eb color=#ffffff align=center valign=center |
  **2. UniLAM Targets**

  Unifies semantic + geometric transitions
r 11.2 3.4 3.8 2.4 #s3 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **3. Clean Dynamics**

  Background appearance drops out

a @s1.right @s2.left stroke=#64748b strokeWidth=0.03
a @s2.right @s3.left stroke=#2563eb strokeWidth=0.04

r 1.0 6.6 14.0 0.9 fill=#f0fdf4 stroke=#bbf7d0 strokeWidth=0.02 align=center valign=center | **Result:** **83.7%** success in unseen rooms on LIBERO-Plus (**+9.7%** over Fast-WAM-Joint)

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Also shows strong in-distribution LIBERO scores and real-world robot deployment generalization.
~~~

~~~slide
@extends closing
#lead: Align robot policies on what changed between frames, not what the room looks like.
#contact: Read the paper: https://arxiv.org/abs/2612.24271 · More on https://mlnews.fyi
~~~

[← Back to ML News (mlnews.fyi)](https://mlnews.fyi) · [Read the original paper (arXiv:2612.24271)](https://arxiv.org/abs/2612.24271)
