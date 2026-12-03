---
name: digimat-docs
description: Where the Digimat HTML documentation is and what it says about Digimat-FE command line, mesh refinement, logging and exit codes
metadata:
  type: reference
---

Docs: `H:\References\Digimat\doc\Basic HTML\digimat_2026.1\` (HTML help, version 2026.1; the Digimat PC runs 2025.1). Digimat-FE guide is under `Digimat_UG_fe\`; settings file keys under `Digimat_IG\Digimat_IG_GS\DIGIMAT_Settings_ini_File.htm`.

Findings (2026-12-03):
- Command line (`Digimat_UG_fe\digi_ug_fe_gui\Command_Line.htm`): only `-runFEWorkflow`, `input=`, `workingDir=`, `feaWorkingDir=`, `jobName=`. No verbose/debug flag.
- `DIGIMAT_Settings.ini` key `DIGIMATFE_mesh_create_log = True` writes a log with CPU information for mesh generation (default False). Digimat uses the first ini it finds: the current working directory first, then the folder in `DIGIMAT_BIN_<version>`.
- Mesher (`digi_ug_fe_rve\Digimat-FE_Mesher.htm`): daf key `nb_refinement_steps` = maximum number of meshing iterations; each iteration remeshes the failed geometries with element size and minimum size × 0.75. Voxel mesh does not support void phases.
- No documented exit codes for Digimat-FE.

Related: [[digimat-failure-behaviour]], [[rve-watchdog-design]].
