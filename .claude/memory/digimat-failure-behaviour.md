---
name: digimat-failure-behaviour
description: How DigimatFE (2025.1) runs fail or hang in this project's batch RVE generation, plus licence limit; constraints for any error-handling/watchdog design
metadata:
  type: project
---

Facts the user confirmed (2026-12-03) about running DigimatFE `-runFEWorkflow` for RVE batches:
- Geometry generation and meshing cannot be run separately; they happen in one run.
- When the matrix is not continuous, Digimat does NOT stop: it logs that matrix generation was unsuccessful and carries on meshing. So the log must be watched while the run is going, to kill it early.
- Run time is highly variable (random geometry): sometimes fast, sometimes slow due to refinement, sometimes hangs 10–12 h until killed by hand. So a fixed "3× normal" timeout doesn't fit.
- Only one Digimat licence token, so jobs must run one at a time (no parallel runs).

Log evidence from past runs in `H:\Students\Zhou_Harry\abaqus\working\<run>\digimat_out\` (checked 2026-12-03):
- Runs actually use Digimat 2025.1 (stdout banner), matching the path in `dataio/digimat/RVE_generation.py` (the old abaqus_digimat copy pointed at 2024.1).
- Per job: `DefaultJobName_<job>.log` (generation log, stops being written before meshing starts) and `logs/output-<job>.txt` (stdout, written by `batched_run` in `dataio/digimat/RVE_generation.py`; it includes generation and then meshing progress: "Split N edges", "INFOR: HybridMesh completes....", "Status : Meshing complete.").
- Matrix failure: `# DIGIMAT FE ERROR : Generation of matrix phase failed.` (one variant ends "...failed with the following error:" + reason, e.g. "invalid face detected"); appears in stdout BEFORE meshing, followed by `DIGIMATFE ANALYSIS TERMINATED WITH WARNINGS`.
- Success: `# DIGIMAT FE INFO : DIGIMATFE ANALYSIS COMPLETED` plus `<job>.inp`. The "Question: FE analysis X failed" line at the very end appears on good runs too (fake Abaqus run), so it means nothing.
- Some runs end "TERMINATED WITH WARNINGS" with no matrix line (e.g. FPM14_1_00, Sensitivity_1_02); cause unknown, their outputs were removed.

**Why:** the user is building error handling so a sensitivity-analysis batch of RVEs runs unattended.
**How to apply:** design around live log monitoring + stall/timeout detection + retry with a new seed, sequential only. See [[rve-watchdog-design]].
