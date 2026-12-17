*From [ML News](https://mlnews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs. Ask your agent: "sdoc me a ..."*

# EgoShift — Simple Visual Explainer

~~~slide
@extends cover
#eyebrow: ML NEWS · PAPER EXPLAINER
#title: EgoShift: Catching Spatial Models That Ignore the Image
#subtitle: Why pooled benchmark scores hide an action-only shortcut in camera-turn tasks
#meta: Faisal Ahmed, John Quarles, Kevin Desai · arXiv:2612.20218 · 5-slide visual guide
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | In ML, robots & AR need **Egocentric Spatial Updating**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | As a camera moves, the model must track where an object sits in 3D space relative to the new view.

r 1.2 3.4 3.6 2.4 #v1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **View 1 + Object**

  Chair is ahead-left
r 6.2 3.4 3.6 2.4 #turn fill=#f1f5f9 stroke=#94a3b8 strokeWidth=0.02 align=center valign=center |
  **Camera Action**

  "Turn 90° left"
r 11.2 3.4 3.6 2.4 #v2 fill=#172038 color=#ffffff align=center valign=center |
  **New Location**

  Visible, hidden, or out of view?

a @v1.right @turn.left stroke=#64748b strokeWidth=0.03
a @turn.right @v2.left stroke=#172038 strokeWidth=0.04

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Used when a robot or headset turns its head and must keep track of objects that leave the frame.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | The catch: **the stated turn gives away answers without looking**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Even with balanced choices and text-only controls, geometry lets a shortcut score 72.3% blind.

r 1.2 3.2 4.6 1.3 #g1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Stated Turn:** "Camera turns 180°"
r 1.2 4.8 4.6 1.3 #g2 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Geometry:** Rules out front-facing options
r 1.2 6.4 4.6 1.3 #g3 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Pooled Score:** Averages easy & hard turns together

r 7.8 4.2 7.0 2.3 #bad fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center |
  **Action-Only Shortcut Wins**

  Model answers from the text turn alone — ignores pixels

a @g1.right @bad.left stroke=#dc2626 strokeWidth=0.03
a @g2.right @bad.left stroke=#dc2626 strokeWidth=0.03
a @g3.right @bad.left stroke=#dc2626 strokeWidth=0.03

r 1 8.1 14 0.5 text=caption color=#64748b align=left | One pooled accuracy number makes vision models look close to solving spatial tracking when they are guessing.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | This paper's audit: **bound every turn to the shortcut ceiling**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | EgoShift (12,786 questions) computes the exact action-only ceiling and tests 36 systems per turn.

r 1.0 3.4 4.0 2.5 #e1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Compute Turn Bound**

  Max score possible using text action alone
r 6.0 3.4 4.0 2.5 #e2 fill=#15803d color=#ffffff align=center valign=center |
  **Pin Every Split**

  Build 12,786 questions right at that ceiling
r 11.0 3.4 4.0 2.5 #e3 fill=#fef3c7 stroke=#fcd34d strokeWidth=0.02 align=center valign=center |
  **At 90° & 180° Turns**

  No frontier model tops 50%; most match no-image

a @e1.right @e2.left stroke=#64748b strokeWidth=0.03
a @e2.right @e3.left stroke=#15803d strokeWidth=0.04

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Trained humans score far higher — proving benchmarks must report accuracy per action, not pooled.
~~~

~~~slide
@extends closing
#lead: If a question names the action, report accuracy per action — or shortcuts masquerade as vision.
#contact: Read the paper: https://arxiv.org/abs/2612.20218 · More on https://mlnews.fyi
~~~

[← Back to ML News (mlnews.fyi)](https://mlnews.fyi) · [Read the original paper (arXiv:2612.20218)](https://arxiv.org/abs/2612.20218)
