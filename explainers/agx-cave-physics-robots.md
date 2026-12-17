*From [ML News](https://mlnews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs. Ask your agent: "sdoc me a ..."*

# AGX Cave — Simple Visual Explainer

~~~slide
@extends cover
#eyebrow: ML NEWS · PAPER EXPLAINER
#title: AGX Cave: Training Robots on Soil, Rocks, and Yielding Ground
#subtitle: Connecting high-fidelity physics simulation to modular RL and imitation learning
#meta: Karam Daaboul et al. · arXiv:2612.15111 · 5-slide visual guide
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | In ML, heavy machines need **Physics-Based Robot Learning**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Robots working outdoors learn via RL in simulators that model real contact, forces, and terrain.

r 1.2 3.4 3.6 2.4 #env stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Deformable World**

  Soil, rocks, yielding ground
r 6.2 3.4 3.6 2.4 #sim fill=#f1f5f9 stroke=#94a3b8 strokeWidth=0.02 align=center valign=center |
  **Coupled Physics**

  Joints, friction & contact
r 11.2 3.4 3.6 2.4 #pol fill=#172038 color=#ffffff align=center valign=center |
  **Learned Policy**

  Scoop, walk, or manipulate

a @env.right @sim.left stroke=#64748b strokeWidth=0.03
a @sim.right @pol.left stroke=#172038 strokeWidth=0.04

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Essential for excavators, forestry, space rovers, and legged robots where every step reshapes the ground.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | The catch: **coupling physics solvers to RL loops is brittle**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Building realistic deformable environments normally demands rare dual expertise in physics and ML.

r 1.2 3.2 4.6 1.3 #p1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Rigid Simulators:** Ignore mud, gravel, and soil flow
r 1.2 4.8 4.6 1.3 #p2 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Custom Glue Code:** Tangled assets, scenes & rewards
r 1.2 6.4 4.6 1.3 #p3 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Long Horizons:** Each scoop changes the pile next

r 7.8 4.2 7.0 2.3 #bad fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center |
  **Policies Fail Outside Toy Worlds**

  Rigid-body training breaks on real deformable terrain

a @p1.right @bad.left stroke=#dc2626 strokeWidth=0.03
a @p2.right @bad.left stroke=#dc2626 strokeWidth=0.03
a @p3.right @bad.left stroke=#dc2626 strokeWidth=0.03

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Teams either use fast toy physics that fail in dirt, or spend months wiring one-off simulation scripts.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | This paper's framework: **separate physics models from RL tasks**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Built on AGX Dynamics & OpenPLX, AGX Cave splits reusable robot physics from learning workflows.

r 1.0 3.4 4.0 2.5 #a1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Reusable Assets**

  Modular OpenPLX robot & soil models
r 6.0 3.4 4.0 2.5 #a2 fill=#15803d color=#ffffff align=center valign=center |
  **Configurable Tasks**

  Swap scenes, rewards & RL or imitation loops
r 11.0 3.4 4.0 2.5 #a3 fill=#f0fdf4 stroke=#bbf7d0 strokeWidth=0.02 align=center valign=center |
  **Proven Skills**

  Truck loading, rock capture & yielding-ground gait

a @a1.right @a2.left stroke=#64748b strokeWidth=0.03
a @a2.right @a3.left stroke=#15803d strokeWidth=0.04

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Open-source on GitHub (Algoryx/agxcave); supports hierarchical RL where a high-level policy chains scoops.
~~~

~~~slide
@extends closing
#lead: Clean separation between physics models and learning loops brings realistic terrain to robot RL.
#contact: Read the paper: https://arxiv.org/abs/2612.15111 · More on https://mlnews.fyi
~~~

[← Back to ML News (mlnews.fyi)](https://mlnews.fyi) · [Read the original paper (arXiv:2612.15111)](https://arxiv.org/abs/2612.15111)
