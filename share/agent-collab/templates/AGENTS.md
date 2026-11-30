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
8. **Temporary files go only under `/Volumes/dev_Oldman/claudeTmp/<project-folder-name>/tmp/`.** Never create scratch files inside the repository.

## Project rules

### Build & test
<!-- e.g. `make test`; how to run a single test; required toolchains -->

### Safety / approvals
<!-- e.g. hardware that must never be touched without the user's approval; destructive commands -->

### Commits
<!-- e.g. message style, branch naming; commits never list Claude/AI as author or Co-Authored-By -->
