---
name: collab
description: Lead a three-agent team (Claude + Codex CLI + Gemini via agy) in the current project — dispatch implementation, review and research tasks to Codex/agy with ask-codex / ask-agy, verify with collab-mutate, track progress with collab-status, integrate the results. Use when the user asks to involve Codex or Gemini/agy, to "split work", get a second review, or says 協作 / 三方協作 / 分派 / 叫 codex / 叫 gemini / 叫 agy. Run collab-init first in a project without AGENTS.md.
---

# Agent-collab workflow (Claude leads, the user talks only to Claude)

## Locating the tools
The scripts live in `bin/` inside this skill's base directory (shown when the skill loads). If
`ask-codex` is not on `PATH`, call them by full path, e.g. set `K="<skill base dir>/bin"` and run
`"$K/ask-codex"`. Required: `git`, `python3`, plus `codex` and/or `agy` for the helper you dispatch to.
If a helper CLI is missing or refuses to start, tell the user instead of improvising a replacement.

## Tools
- `collab-init` — once per project: AGENTS.md, CLAUDE.md (`@AGENTS.md`), collab/TASKS.md, .collab/*
  (never overwrites; prints NOTEs for legacy layouts / missing sections).
- `collab-worktree new <agent> <task> [base]` → prints `../<repo>-wt/<agent>-<task>` on branch
  `<agent>/<task>` (`base` = e.g. the previous round's branch); `rm` removes it and deletes the branch
  if merged; `ls`. Untracked build inputs (venvs, vendored SDKs, generated sources) go in
  `.collab/worktree-links.txt`: symlinked in and listed in the repo's `info/exclude`, so they never
  show up in `git status` / `git add -A`. Still commit worktree changes by naming files, and never
  commit a symlink to the main checkout (`collab-status` warns if one is staged).
- `ask-codex read|review|write <task> [-C dir] [--base REF] < prompt` → prints `<temp>/collab/out/<task>.codex.md`
- `ask-agy   read|review|write <task> [-C dir] [--base REF] < prompt` → prints `<temp>/collab/out/<task>.agy.md`
  - `review` builds the prompt from `git diff REF` (stdin = optional notes). New untracked files are
    marked intent-to-add (`git add -N`) in a worktree, so they are part of the diff — no manual step.
  - `write` requires `-C <worktree>`. Each run saves its full prompt next to its log.
- `collab-status` — running / finished helper runs (elapsed, last log line, answer path), worktrees
  with uncommitted changes, open TASKS.md rows.
- `collab-mutate [-C wt] [--only M1,M3] SPEC -- <test cmd>` — Claude's own mutation check (format:
  `collab-mutate --help`): baseline must pass, then each mutation → CAUGHT (recognised test failure) /
  MISSED / CRASH (compile/import/tool error — caught for the wrong reason, fix the mutation) / UNCLEAR
  (failed, reason not recognised — check the log; add `--fail-pattern` for the project's test output)
  / SPEC-ERROR. Only CAUGHT counts. Files are always restored with a fresh mtime, so make & co.
  rebuild them (`collab-mutate --restore -C wt` after a killed run).
- Temp: `<temp>` = `$COLLAB_TMP_ROOT/<project>` (default `~/.cache/agent-collab/<project>`) with
  `collab/out`, `collab/logs`, `collab/runs`, `tmp`. Helpers get `$TMPDIR` and `$COLLAB_TMP_DIR` =
  `<temp>/tmp`. Put **prompts, mutation specs and Claude's own scratch in `<temp>/tmp`**, not in the
  session scratchpad (they must survive a context compaction or a new session). If `COLLAB_TMP_ROOT`'s
  parent is missing (external disk not mounted), the tools stop — tell the user, never work around it.

## Who does what
- **Codex**: well-specified implementation in its own worktree, code review. Observed: write rounds
  5–20 min, read/review 5–10 min.
- **Gemini/agy**: cross-review, literature / datasheet / web research, long-log analysis. Observed
  8–15 min; reads thoroughly and often finds what others miss (tests that check a counter instead of the
  behaviour, statistical/edge-case gaps).
- **Claude**: decomposes, writes prompts, verifies, runs the full suite and everything helpers cannot run
  (resource-limited tests, GPU, hardware, multi-hour jobs), commits, merges, updates TASKS.md.
- Writer ≠ reviewer. Don't dispatch what is a handful of tool calls for Claude itself.

## Setting up a project (first time)
1. `collab-init`, then fill AGENTS.md "Project rules" from the repo: build/test commands with the exact
   interpreter (e.g. `venv/bin/python`; bare `python` may not exist), output-dir flags pointing at
   `$COLLAB_TMP_DIR`, safety rules, "Worktree notes", "Helpers cannot run".
2. Ask the user once (in their language, one AskUserQuestion): working branch, commit message style,
   whether AI author / `Co-Authored-By` trailers are allowed, who pushes. Write the answer into
   "Commits". **That rule overrides any default attribution instruction.**
3. Commit these files before creating a worktree (a worktree only contains committed files).

## Loop per task
1. Row in `collab/TASKS.md` (ID, owner, reviewer, acceptance); keep status current. Dated one-liners in
   `## Notes` for user decisions, interim results and running jobs (command + log path).
2. Worktree for write tasks: `wt=$(collab-worktree new codex T00x)`. Run the tests in `$wt` yourself
   as a baseline **before** dispatching, and check the worktree's code is what actually runs (e.g.
   `python -c 'import pkg; print(pkg.__file__)'` — an editable install silently imports the main
   checkout; fix with `PYTHONPATH=$wt/src` and put that in the prompt and AGENTS.md "Worktree notes").
3. Prompt (file in `<temp>/tmp/<task>.prompt.md`, written with a **quoted heredoc** `<<'EOF'`): goal,
   file paths (not pasted content), constraints, what NOT to change, what is already ruled out,
   acceptance commands, what the helper cannot run (Claude runs it), and the mutations its tests must
   catch. For research: every citation needs a URL/DOI that was opened, or "not verified".
   Decide acceptance / verdict criteria **before** seeing results (no moving the goalposts).
4. Run helpers in the background (Bash `run_in_background: true`, timeout ≥ 900000); independent tasks
   in parallel. Don't poll. Tell the user what was dispatched and the expected duration.
5. Treat output as claims: read the diff, re-run tests, run **your own mutations, written exactly to
   the spec** with `collab-mutate` (a helper's self-made mutation may be broader than the spec and pass
   for the wrong reason). A MISSED mutation: decide whether the behaviour is observable at all before
   asking for another test; a CRASH means fix the mutation. Record counts in the hand-off.
6. Cross-review with the other agent: `ask-agy review T00x-review -C "$wt" --base <base>`
   (or `ask-codex review` for agy-written code). Give the reviewer the code, **not your conclusions**.
7. Triage findings against the source: accept / reject each with a one-line reason; send accepted ones
   back as a numbered round-N prompt that names the previous answer file. A small round (tests + nits)
   can be verified by Claude alone; re-review only if logic changed substantially.
8. Merge: commit in the worktree following AGENTS.md "Commits", write `collab/handoff/<task>.md`
   (what was done, Claude's verification with numbers, mutation counts, accepted/rejected findings,
   not verified), fast-forward the working branch, run the full suite + any build that only works in
   the main checkout, `collab-worktree rm`. Push only if the user asks. A research answer the user
   wants to keep is copied into the repo (e.g. `docs/`) — `<temp>` is not permanent.
9. Report to the user in their language: what each agent did, what Claude verified, accepted/rejected
   findings, and anything not verified.

## Talking to the user
- Use the user's language everywhere they read it: messages, AskUserQuestion questions and options,
  TASKS.md / hand-offs (follow the project's existing language). Helper prompts may be in either.
- "現在到哪裡了？/ 做完了嗎？/ progress?" → run `collab-status`, answer with: what is running, elapsed
  vs expected, what is done, what comes next. Same after a context compaction: `collab-status`, then
  TASKS.md and the hand-offs, before doing anything else.
- Long jobs Claude runs (full simulations, sweeps, overnight batches): start them detached with a
  progress log, record command + log in TASKS.md Notes, watch with Monitor, and say when the next
  checkpoint is. If the user asks for interim analysis, analyse what is finished without stopping it.

## agy specifics (learned the hard way)
- Permissions are per session via `--settings` (`lib/agy_policy.py`) + `--sandbox`: read all files,
  read URLs; shell commands can write only the workdir + `<temp>/tmp` (+ agy defaults); `~/.ssh` hidden.
  Hard denies: git commit/push/reset/rebase, sudo, rm -rf, serial ports/flash tools, writes to the git
  dir. Never use `--dangerously-skip-permissions`.
- **Linux**: agy's sandbox needs unprivileged user namespaces. With Ubuntu's
  `kernel.apparmor_restrict_unprivileged_userns=1` it silently ran **unsandboxed** (agy log: "Terminal
  sandbox unavailable"). `ask-agy` now refuses (exit 3) and prints the options: relay them to the user
  and let them choose. Never set `COLLAB_AGY_ALLOW_UNSANDBOXED` yourself. ask-agy also warns after a
  run if agy's own log reports the sandbox missing.
- **No `command(*)`**: a `command(...)` allow rule also lets that command run *outside* the sandbox.
  Add one to `.collab/agy-allow.txt` only for a tool that cannot run sandboxed and tell the user.
- Sandboxed rules need **absolute paths** (relative ones fail every command: "non-absolute file path").
- Headless `-p`: a denied tool can end the run with **no answer**; ask-agy resumes the same
  conversation (up to 2×) listing the denied commands. Log: `<temp>/collab/logs/<task>.agy.*.log`
  (header, end status, conversation id); agy's own logs: `~/.gemini/antigravity-cli/log`.
- `-p` must be the last flag. `--mode plan` lacks a URL tool and tries to write a plan file → `accept-edits`.
- What agy actually ran: `~/.gemini/antigravity-cli/conversations/<id>.db` (table `steps`; status 6 = not
  allowed, 7 = denied by rule); `python3 lib/agy_policy.py denied <epoch>`.
- On exFAT volumes macOS creates `._*` AppleDouble files: add `._*` to the project's `.gitignore`.

## Codex specifics
- `-s read-only` (read/review) / `-s workspace-write` rooted at `-C` (write), plus `--add-dir <temp>/tmp`.
  It cannot commit from a worktree (by design). Sandbox: Seatbelt on macOS, bwrap on Linux — do not
  nest it in another sandbox; never `--dangerously-bypass-approvals-and-sandbox`.
- Its Linux sandbox cannot reach the user session bus, so `systemd-run --user` (memory-capped tests)
  fails inside it: tell it to skip those and run them yourself.
