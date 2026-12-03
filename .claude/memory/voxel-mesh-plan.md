---
name: voxel-mesh-plan
description: User plans to test voxel meshing vs conforming later, to avoid Digimat meshing hangs; agreed test approach and what's still needed
metadata:
  type: project
---

On 2026-12-03 the user said they will try voxel meshing later (not now) as a way around conforming-mesh hangs.

- Their "voids" are `type = inclusion_fe` phases with the Air material, not Digimat's void phase type, so the docs' "voxel not supported for voids phases" restriction probably doesn't apply (untested; also unsure whether `interface_behavior = perfectly_bonded` counts as an "interface").
- Agreed test: same ~5 seeds, conforming (reference) vs voxel at several resolutions; compare effective conductivity tensor (HFL.py), mesh vs geometry volume fractions, run time; voxel is acceptable if its error is well below the seed-to-seed scatter.
- Still needed from the user: the .daf MESH keywords for voxel (save a template from the GUI), their accuracy target, and whether local heat-flux fields matter or only the effective tensor.
- Existing folders `meshConv_main` / `meshConv_S4` in H:\Students\Zhou_Harry\abaqus\working may hold an earlier convergence-study workflow.

**Why:** conforming meshing can refine for hours (see [[digimat-docs]] on nb_refinement_steps); voxel meshing can't hang.
**How to apply:** when the user comes back to voxel meshing, start from this plan instead of re-deriving it.
