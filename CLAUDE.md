# digimat_scripts

Scripts for the Digimat-FE → Abaqus workflow: generate RVEs in batches (`dataio/digimat/RVE_generation.py`, run via `scripts/`), add fibre orientations and convert to Abaqus input files, and post-process results (`post/`). Run scripts as modules from the parent folder, e.g. `python -m digimat_scripts.scripts.singleTemplate`. The old `abaqus_digimat` repo was merged in here (files only) on 2026-12-03.

## Check this computer's Claude Code setup (first thing each session)
This project may be opened on more than one computer. At the start of a session, check quietly and only speak up if something is missing:
1. `%USERPROFILE%\.claude\CLAUDE.md` should be a symbolic link to `%OneDriveConsumer%\claude-config\CLAUDE.md` (my personal rules, synced through my personal OneDrive).
   If it's missing, tell me and give me this command to run in an **admin** PowerShell (Windows requires admin for file links):
   `New-Item -ItemType SymbolicLink -Path "$env:USERPROFILE\.claude\CLAUDE.md" -Target "$env:OneDriveConsumer\claude-config\CLAUDE.md"`
   If the OneDrive file itself doesn't exist yet, tell me to sign in to my personal OneDrive and let `claude-config` sync first.
2. This project's auto-memory folder (`%USERPROFILE%\.claude\projects\<this project's slug>\memory`) should be a directory junction to `<this project>\.claude\memory`.
   If it isn't, ask me whether to set it up (no admin needed), then: move any files it has into `<this project>\.claude\memory` without overwriting newer ones, delete the folder, and create the junction with
   `New-Item -ItemType Junction -Path <memory folder> -Target <this project>\.claude\memory`.
