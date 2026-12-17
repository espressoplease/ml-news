*From [ML News](https://mlnews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs. Ask your agent: "sdoc me a ..."*

# CutTex — Simple Visual Explainer

~~~slide
@extends cover
#eyebrow: ML NEWS · PAPER EXPLAINER
#title: CutTex: Razor-Sharp 3D Textures Without UV Seams
#subtitle: Giving smooth surface texture blobs learnable cut lines and height layers
#meta: Heyuan Li et al. · arXiv:2612.07945 · 5-slide visual guide
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | In ML, **Heat Kernel Textures** paint 3D meshes without UV unwrapping
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Instead of flattening a 3D shape onto a 2D image, learnable oval color blobs live directly on the surface.

r 1.2 3.5 3.6 2.2 #mesh stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **3D Mesh Surface**

  No 2D UV map needed
r 6.2 3.5 3.8 2.2 #hk fill=#f1f5f9 stroke=#94a3b8 strokeWidth=0.02 align=center valign=center |
  **Smooth Color Blobs**

  Learnable oval heat kernels
r 11.4 3.5 3.6 2.2 #tex fill=#172038 color=#ffffff align=center valign=center |
  **Seamless 3D Look**

  Zero seam distortion

a @mesh.right @hk.left stroke=#64748b strokeWidth=0.03
a @hk.right @tex.left stroke=#172038 strokeWidth=0.04

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Used in 3D graphics and neural rendering to represent textures smoothly on complex shapes.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | The catch: **soft oval blobs blur crisp text, logos, and barcodes**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Because each blob fades out gradually, color leaks across sharp edges — and negative fixes ripple errors.

r 1.2 3.2 4.6 1.3 #b1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Soft Oval Footprint:** Bleeds past sharp borders
r 1.2 4.8 4.6 1.3 #b2 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Negative Color Fixes:** Ripple across neighbors
r 1.2 6.4 4.6 1.3 #b3 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Clamped RGB:** Blocks learning gradients

r 7.8 4.2 7.0 2.3 #bad fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center |
  **Blurry Edges & Ringing Artifacts**

  High-contrast graphics & text lose crispness

a @b1.right @bad.left stroke=#dc2626 strokeWidth=0.03
a @b2.right @bad.left stroke=#dc2626 strokeWidth=0.03
a @b3.right @bad.left stroke=#dc2626 strokeWidth=0.03

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Trying to cancel color bleed with negative residuals triggers chain reactions across nearby blobs.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | This paper's twist: **learnable cut lines + virtual height layers**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | CutTex slices blobs cleanly along edges and stacks them like paint layers — keeping RGB strictly in [0, 1].

r 1.0 3.4 3.8 2.4 #c1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **1. Learnable Cut Line**

  Trims each blob right at the edge
r 5.8 3.4 4.4 2.4 #c2 fill=#15803d color=#ffffff align=center valign=center |
  **2. Virtual Height**

  Higher blobs paint cleanly over lower ones
r 11.2 3.4 3.8 2.4 #c3 fill=#f0fdf4 stroke=#bbf7d0 strokeWidth=0.02 align=center valign=center |
  **3. Direct RGB [0, 1]**

  No negative hacks; cuts stored only if used

a @c1.right @c2.left stroke=#64748b strokeWidth=0.03
a @c2.right @c3.left stroke=#15803d strokeWidth=0.04

r 1.0 6.6 14.0 0.9 fill=#f0fdf4 stroke=#bbf7d0 strokeWidth=0.02 align=center valign=center | **Result:** Sharper text, barcodes & logos on 3D meshes with minimal extra storage (open-source code)

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Works on both crisp high-contrast labels and natural textures without altering the 3D mesh geometry.
~~~

~~~slide
@extends closing
#lead: Give smooth 3D texture blobs a clean scissor cut and layer order — sharp edges, zero UV seams.
#contact: Read the paper: https://arxiv.org/abs/2612.07945 · More on https://mlnews.fyi
~~~

[← Back to ML News (mlnews.fyi)](https://mlnews.fyi) · [Read the original paper (arXiv:2612.07945)](https://arxiv.org/abs/2612.07945)
