---
name: rve-watchdog-design
description: State of the Digimat RVE watchdog runner (batched_run in dataio/digimat/RVE_generation.py): defaults that are guesses, and what is still untested on the Digimat PC
metadata:
  type: project
---

Watchdog runner pushed to trxboomer/digimat main on 2026-12-03 (commit c98fba5). Tested only against a fake Digimat on the user's laptop (no Digimat installed there).

Still unverified on the Digimat PC (as of 2026-12-03):
- that taskkill of the process tree + killing processes under the Digimat install folder really frees the single licence within LICENCE_RELEASE_WAIT_S (15 s);
- stall_s = 30 min is a guess; the user should tune it from the `longest_quiet_s` column of rve_summary.csv after a first real batch;
- killing on "TERMINATED WITH WARNINGS" was chosen because the user deleted such runs by hand; they can drop it from FAIL_PATTERNS;
- the code needs Python 3.10+.

**Why:** the user runs sensitivity-analysis batches unattended; see [[digimat-failure-behaviour]] for the failure modes this is built around.
**How to apply:** when the user reports results from a real batch, check these points first before changing the design.
