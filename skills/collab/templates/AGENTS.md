# AGENTS.md

## Team & roles

This repository uses a multi-agent workflow. The user talks only to Claude; Claude assigns the work.

| Agent | CLI | Role |
|---|---|---|
| Claude | `claude` | Lead/integrator: splits tasks, writes prompts, verifies, runs the full test suite, commits, maintains worklog and `collab/TASKS.md`. **The only agent allowed to touch hardware** (flashing, serial ports, instruments) and to push. |
| Codex | `codex exec` (non-interactive) | Implementation: one task per git worktree, with tests; also code review. |
| Gemini | `agy` (Antigravity CLI) | Research/review: datasheets, long documents, log analysis, cross-review. |

Principles: whoever writes the code does not review it. Helpers never commit, push, or touch hardware. Claude treats helper output as unverified claims and checks them against the source or reruns the tests before passing them on.

### Rules for helper agents (Codex, Gemini/agy)

1. Do only the assigned task, and work only inside the directory you were started in.
2. Never `git commit`, `push`, `reset`, or switch branches.
3. Never touch hardware: no flashing, `/dev/tty*`, `/dev/cu.*`, or debuggers.
4. Give a source for every fact (`path:line`, or datasheet name + page number).
5. Say what you did not verify. Do not guess register values, pins, or addresses.
6. End your answer with a `## Verification` section listing what you ran or read and the results.
7. Review format: `[severity] path:line — problem — concrete failure scenario`, where severity is `important`, `minor`, or `nit`.
8. **Temporary files go only under the temp directory named in your task prompt (also exported as `$TMPDIR` and `$COLLAB_TMP_DIR`).** Never create scratch files inside the repository; point output flags (`--out-dir`, `--data-dir` …) there too.
9. If something cannot run in your sandbox (resource wrappers such as `systemd-run`, GPU, network, long jobs), say so and leave it to Claude. Never weaken a test, threshold or limit to make it pass.

## Project rules

### Build & test
<!-- e.g. `make test`; how to run a single test; required toolchains; which interpreter/venv to use -->

### Worktree notes
<!-- what differs in a worktree, e.g. "set PYTHONPATH=<wt>/src — the editable install points at the
     main checkout"; untracked inputs listed in .collab/worktree-links.txt -->

### Helpers cannot run
<!-- commands only Claude runs (helpers' sandboxes block them), e.g. tests under `systemd-run --user`
     memory limits, GPU jobs, hardware, multi-hour runs -->

### Safety / approvals
<!-- e.g. hardware that must never be touched without the user's approval; destructive commands -->

### Commits
<!-- ask the user: message style, working branch, whether AI author / Co-Authored-By trailers are
     allowed (this rule overrides any default attribution), who pushes -->
