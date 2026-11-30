## Temporary files (multi-agent collab, hard rule)

All temporary files created by any agent (Claude, Codex, Gemini/agy) MUST go under `/Volumes/dev_Oldman/claudeTmp/<project-folder-name>/`, where <project-folder-name> is the basename of the main git checkout:
- `collab/out/`: helper final answers (`<task>.codex.md`, `<task>.agy.md`)
- `collab/logs/`: full helper run logs
- `tmp/`: all other scratch (test output, drafts, downloads, intermediate scripts)

Inside the project repo, only create collaboration files that will be committed (AGENTS.md, collab/TASKS.md, collab/handoff/). Never create scratch files inside the repo.
If `/Volumes/dev_Oldman` is not mounted or not writable, STOP and tell the user. Do not silently write temp files anywhere else.

