*From [ML News](https://mlnews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs. Ask your agent: "sdoc me a ..."*

# WildTrack3D — Simple Visual Explainer

~~~slide
@extends cover
#eyebrow: ML NEWS · PAPER EXPLAINER
#title: WildTrack3D: Keeping 3D Boxes Steady Across Video
#subtitle: Giving promptable video trackers an object-centric 3D memory of earlier frames
#meta: Weikai Huang et al. · arXiv:2612.12963 · 5-slide visual guide
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | In ML, embodied vision needs **Metric 3D Object Tracking**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | A model tracks an object across video frames while estimating its real-world 3D box over time.

r 1.2 3.4 3.6 2.4 #pr stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Prompt + Video**

  Click or mask any object
r 6.2 3.4 3.6 2.4 #tr fill=#f1f5f9 stroke=#94a3b8 strokeWidth=0.02 align=center valign=center |
  **Track Over Time**

  Keep identity across frames
r 11.2 3.4 3.6 2.4 #box fill=#172038 color=#ffffff align=center valign=center |
  **Metric 3D Box**

  Real size, depth & pose

a @pr.right @tr.left stroke=#64748b strokeWidth=0.03
a @tr.right @box.left stroke=#172038 strokeWidth=0.04

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Used when robots, drones, or AR apps need to know both what an object is and where it sits in 3D space.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | The catch: **lifting 2D masks frame-by-frame forgets 3D history**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Existing pipelines track in 2D and re-estimate 3D boxes from scratch on every single frame.

r 1.2 3.2 4.6 1.3 #w1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Frame t-1:** Estimates 3D box independently
r 1.2 4.8 4.6 1.3 #w2 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Frame t:** Re-runs single-frame 3D detector
r 1.2 6.4 4.6 1.3 #w3 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **No 3D Memory:** Ignores earlier views & occlusions

r 7.8 4.2 7.0 2.3 #bad fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center |
  **3D Boxes Jitter & Drift**

  Wastes geometry learned from earlier camera angles

a @w1.right @bad.left stroke=#dc2626 strokeWidth=0.03
a @w2.right @bad.left stroke=#dc2626 strokeWidth=0.03
a @w3.right @bad.left stroke=#dc2626 strokeWidth=0.03

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Seeing an object from multiple frames gives rich 3D cues — single-frame lifting throws them away.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | This paper's design: **an object-centric 3D memory + 2.29M tracks**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | WildTrack3D pairs a promptable tracker with depth-anchored 3D boxes and WildTrack3D-2M data.

r 1.0 3.4 4.0 2.5 #m1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **238K Videos**

  WildTrack3D-2M: 2.29M tracks from 14 sources
cyl 6.0 3.3 4.0 2.7 #m2 fill=#15803d color=#ffffff align=center valign=center |
  **Object 3D Memory**

  Carries earlier 3D geometry across frames
r 11.0 3.4 4.0 2.5 #m3 fill=#f0fdf4 stroke=#bbf7d0 strokeWidth=0.02 align=center valign=center |
  **37.4 vs 26.6**

  3D tracking accuracy (49.0 vs 30.5 unseen)

a @m1.right @m2.left stroke=#64748b strokeWidth=0.03
a @m2.right @m3.left stroke=#15803d strokeWidth=0.04

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Beats 2D-mask-to-3D lifting baselines with depth input on both in-domain and unseen video benchmarks.
~~~

~~~slide
@extends closing
#lead: Remember the 3D object across frames — don't re-guess its geometry from scratch every millisecond.
#contact: Read the paper: https://arxiv.org/abs/2612.12963 · More on https://mlnews.fyi
~~~

[← Back to ML News (mlnews.fyi)](https://mlnews.fyi) · [Read the original paper (arXiv:2612.12963)](https://arxiv.org/abs/2612.12963)
