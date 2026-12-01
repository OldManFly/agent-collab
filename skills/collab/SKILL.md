---
name: collab
description: Lead a three-agent team (Claude + Codex CLI + Gemini via agy) in the current project — dispatch implementation, review and research tasks to Codex/agy with ask-codex / ask-agy, integrate their results. Use when the user asks to involve Codex or Gemini/agy, to "split work", get a second review, or says 協作 / 分派 / 叫 codex / 叫 gemini / 叫 agy. Run collab-init first in a project without AGENTS.md.
---

# Agent-collab workflow (Claude leads, the user talks only to Claude)

## Locating the tools
The scripts live in `bin/` inside this skill's base directory (shown when the skill loads). If
`ask-codex` is not on `PATH`, call them by full path, e.g. set `K="<skill base dir>/bin"` and run
`"$K/ask-codex"`. Required on the machine: `git`, `python3`, plus `codex` and/or `agy` for the helper
you dispatch to. If a helper CLI is missing, tell the user instead of improvising a replacement.

## Tools
- `collab-init` — once per project: AGENTS.md, CLAUDE.md (`@AGENTS.md`), collab/TASKS.md, .collab/*
  (never overwrites). Then fill the AGENTS.md "Project rules" section from the repo (build/test
  commands, safety rules, commit rules) and **commit these files before creating any worktree**
  (a worktree only contains committed files).
- `collab-worktree new <agent> <task>` → prints the worktree path (`../<repo>-wt/<agent>-<task>`,
  branch `<agent>/<task>`); `rm` / `ls`. Untracked build inputs (vendored SDKs, `libs/`, generated
  sources) must be listed in `.collab/worktree-links.txt` or builds fail in the worktree. `rm` removes
  those symlinks first.
- `ask-codex read|write <task> [-C dir] < prompt` → prints `<temp>/collab/out/<task>.codex.md`
- `ask-agy read|review|write <task> [-C dir] [--base REF] < prompt` → prints `<temp>/collab/out/<task>.agy.md`.
  `review` builds the review prompt itself from `git diff REF` (stdin = optional notes).
  write mode requires `-C <worktree>`.
- Temp files: `<temp>` = `$COLLAB_TMP_ROOT/<project>` (default `~/.cache/agent-collab/<project>`),
  with `collab/out`, `collab/logs`, `tmp`. Put Claude's own scratch in `<temp>/tmp` too. If
  `COLLAB_TMP_ROOT` is set and its parent is missing (e.g. external disk not mounted), the tools stop
  with an error — tell the user, never work around it.

## Who does what
- **Codex**: well-specified implementation in its own worktree (minutes); code review.
- **Gemini/agy**: cross-review, datasheet/web research, long-log analysis (slower, ~10 min, but reads
  more thoroughly — it often finds issues others miss, e.g. tests that check a counter instead of the
  behaviour).
- **Claude**: decomposes, writes prompts, verifies, runs the full suite, commits, merges, updates
  TASKS.md. Claude alone touches hardware/serial ports/flashing (if the project has any) and pushes.
- Writer ≠ reviewer. Don't dispatch what is a handful of tool calls for Claude itself.

## Loop per task
1. Row in `collab/TASKS.md` (ID, owner, reviewer, acceptance). Update status as it moves.
2. Worktree for write tasks: `wt=$(collab-worktree new codex T00x)`, then run the test suite in `$wt`
   yourself as a baseline **before** dispatching (catches missing links/toolchain early).
3. Prompt: goal, file paths (not pasted content), constraints, what NOT to change, what is already
   ruled out, acceptance commands, and for each fix the mutation that a new test must catch.
   Write prompts with a **quoted heredoc** (`<<'EOF'`): an unquoted heredoc executes backticks and
   `$(...)`. Need a variable inside? write the file with a quoted heredoc and put the path in it.
4. Run helpers in the background (Bash `run_in_background: true`, timeout ≥ 900000); independent
   tasks in parallel. Do not poll; tell the user the expected duration.
5. Treat output as claims: read the diff, re-run tests, and run **your own mutations, written exactly
   to the spec** (a helper's self-made mutation may be broader than the spec and pass for the wrong
   reason). For a mutation that is not caught, decide whether the behaviour is observable at all
   before asking for another test; record the reasoning in the hand-off.
6. Cross-review with the other agent: `ask-agy review T00x-review -C "$wt" --base <base>`.
   Give the reviewer the code, **not your conclusions** (keeps it independent).
7. Triage review findings against the source: accept / reject each with a one-line reason; send the
   accepted ones back as a numbered round-2 prompt. A small round 2 (tests + nits) can be verified by
   Claude alone; re-review only if logic changed substantially.
8. Merge: commit in the worktree following the project's commit rules (AGENTS.md), add your review
   result to `collab/handoff/<task>.md`, fast-forward the working branch, run the full suite + any
   build that only works in the main checkout, `collab-worktree rm`, delete the branch. Push only if
   the user asks.
9. Report to the user in their language: what each agent did, what Claude verified,
   accepted/rejected findings, and anything not verified.

## agy specifics (learned the hard way)
- Permissions are per session via `--settings` (`lib/agy_policy.py`) + `--sandbox` (terminal sandbox;
  verified on macOS Seatbelt): read all files, read URLs (`read_url(*)`); shell commands can write only
  the workdir + the project temp dir (+ agy defaults: /tmp, build caches); `~/.ssh` is hidden. Hard
  denies: git commit/push/reset/rebase, sudo, rm -rf, serial ports/flash tools, writes to the absolute
  git dir. Never use `--dangerously-skip-permissions`.
- **No `command(*)`**: a `command(...)` allow rule also lets that command run *outside* the sandbox.
  Add a project grant to `.collab/agy-allow.txt` only for a tool that cannot run sandboxed (docker,
  system services) and tell the user it bypasses the sandbox.
- Sandboxed rules need **absolute paths** (a relative `write_file(.git/)` made every command fail with
  "sandbox configuration error: … non-absolute file path").
- Headless `-p`: a denied tool can end the run with **no answer** (stderr: "jetski: no output
  produced"). ask-agy then resumes the same conversation (`--conversation <id>`) listing the denied
  commands; if it still fails, read `<temp>/collab/logs/<task>.agy.*.log`.
- `-p` must be the last flag. `--mode plan` lacks a URL tool and tries to write a plan file → use
  `accept-edits`. agy fetches web pages with `search_web` or `curl`.
- On Linux, `--sandbox` can silently fail under the AppArmor unprivileged-userns restriction (agy then
  runs unsandboxed). Warn the user before relying on it there; check `~/.gemini/antigravity-cli/log`.
- On exFAT volumes macOS creates `._*` AppleDouble files: add `._*` to the project's `.gitignore`.
- To see what agy actually ran: its conversation DB `~/.gemini/antigravity-cli/conversations/<id>.db`
  (table `steps`; status 6 = not allowed, 7 = denied by rule); `python3 lib/agy_policy.py denied <epoch>`.

## Codex specifics
- `-s read-only` / `-s workspace-write` (rooted at `-C`); `--add-dir` the project temp dir for scratch.
  It cannot commit from a worktree (by design). Its sandbox is Seatbelt on macOS, bwrap/landlock on
  Linux: do not nest it in another sandbox, and do not use `--dangerously-bypass-approvals-and-sandbox`.
