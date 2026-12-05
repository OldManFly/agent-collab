# agent-collab

A Claude Code skill that lets **Claude lead a small team**: it splits the work, dispatches
implementation and review tasks to **Codex CLI** and research / cross-review tasks to **Gemini via
agy (Antigravity CLI)**, then verifies the results itself before committing. You only talk to Claude.


## What's inside

```
.claude-plugin/          plugin + marketplace manifest (install via /plugin)
skills/collab/
  SKILL.md               the workflow Claude follows (roles, task loop, lessons learned)
  bin/ask-codex          dispatch to Codex: read / review (prompt built from git diff) / write (only inside -C <worktree>)
  bin/ask-agy            dispatch to agy: read / review / write; refuses to run if agy's sandbox is unavailable
  bin/collab-worktree    new / rm / ls — one git worktree per task, symlinks untracked build inputs
  bin/collab-status      progress: running/finished helper runs, dirty worktrees, open tasks
  bin/collab-mutate      Claude's own mutation check: apply each spec mutation, run tests, restore
  bin/collab-init        once per project: AGENTS.md, CLAUDE.md, collab/TASKS.md, .collab/* (never overwrites)
  bin/collab-paths       shared helper: project name + temp paths
  lib/agy_policy.py      per-session agy permissions (--settings, nothing saved) + denied-command lookup
  lib/status.py, lib/mutate.py   backends of collab-status / collab-mutate
  templates/             AGENTS.md, TASKS.md, handoff template
  extras/                optional global temp-file rule
install.sh               manual installer
```

## Requirements

- [Claude Code](https://claude.com/claude-code), `git`, `python3`, bash (macOS `/bin/bash` 3.2 is fine)
- At least one helper: [`codex`](https://github.com/openai/codex) and/or `agy` (Antigravity CLI), already logged in

## Install

**Option A — Claude Code plugin** (inside Claude Code):

```
/plugin marketplace add OldManFly/agent-collab
/plugin install agent-collab@agent-collab
```

The skill shows up as `agent-collab:collab`. Claude calls the tools by full path from the plugin
directory, so nothing has to be on your `PATH`.

**Option B — install script:**

```bash
git clone https://github.com/OldManFly/agent-collab.git
cd agent-collab
./install.sh            # copy skill to ~/.claude/skills/collab, link tools into ~/.local/bin
./install.sh --link     # or: symlink the skill, so `git pull` updates it
```

Other flags: `--no-bin` (don't touch `~/.local/bin`), `--global-rules` (append the temp-file rule to
`~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.gemini/config/AGENTS.md`), `--uninstall`.

## Usage

In a git project, just ask Claude, e.g. *"use codex to implement X and have agy review it"* or
*"get a second review from agy"*. The first time, Claude runs `collab-init` to create `AGENTS.md`
and `collab/TASKS.md`; fill in the "Project rules" section (build/test commands, safety rules,
commit rules) and commit them.

Typical loop: Claude adds a task row → creates a worktree → dispatches with `ask-codex write` →
re-runs tests and its own mutation checks (`collab-mutate`) → `ask-agy review` → triages findings →
merges, cleans up the worktree, and reports back. Ask "where are we?" at any time: Claude runs
`collab-status`.

## Temp files

Helper answers, logs and scratch go to `$COLLAB_TMP_ROOT/<project>/{collab/out,collab/logs,tmp}`
(default `~/.cache/agent-collab`), never into your repo. If you point `COLLAB_TMP_ROOT` at an external
disk and it isn't mounted, the tools stop with an error instead of writing somewhere else.

## Safety model

- **Codex**: its own sandbox. `read` uses `-s read-only`; `write` uses `-s workspace-write` rooted at
  the worktree, plus `--add-dir` for the temp dir.
- **agy**: `--sandbox` + `proceed-in-sandbox`. It can read any file and the web; shell commands can
  write only the working dir and the temp dir; `~/.ssh` is hidden.
  - Always denied: `git commit/push/reset/rebase`, `sudo`, `rm -rf`, serial ports / flashing tools,
    writes to the git directory.
  - There is deliberately **no `command(*)`** grant: a `command(...)` allow rule lets that command run
    outside the sandbox. Per-project extra grants go in `.collab/agy-allow.txt`.
  - On Linux, agy's sandbox needs unprivileged user namespaces. On Ubuntu with
    `kernel.apparmor_restrict_unprivileged_userns=1` it is unavailable and agy would silently run
    unsandboxed, so `ask-agy` refuses to start and tells you the options
    (`sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0`, or opt in for the session with
    `COLLAB_AGY_ALLOW_UNSANDBOXED=1`).
- Helpers never commit or push; Claude reviews and commits. No `--dangerously-*` flags are used.

Tested on macOS (claude 2.1.332, codex-cli 0.172.0, agy 1.5.20) and used on Linux (Ubuntu, codex-cli
0.172.0, agy 1.5.24) in two research projects: 9 tasks through the full dispatch → mutation check →
cross-review → merge loop (`ask-codex write/read`, `ask-agy read/review`). New in 0.2 and tested only in
a scratch repo so far: `ask-codex review`, `collab-status`, `collab-mutate`.

## License

[MIT](LICENSE)

---

## 中文快速上手

讓 Claude 當隊長：你只跟 Claude 講話，它把任務拆開，實作／review 派給 Codex，研究／交叉審查派給
Gemini（agy），自己驗收後再 commit。

1. 安裝（二選一）
   - Claude Code 內：`/plugin marketplace add OldManFly/agent-collab`，再 `/plugin install agent-collab@agent-collab`
   - 或 clone 後執行 `./install.sh`（`--link` 用 symlink，之後 `git pull` 即更新）
2. 需要：`git`、`python3`，以及已登入的 `codex` 和／或 `agy`。
3. 在 git 專案裡對 Claude 說「叫 codex 實作 X，再叫 agy review」之類的話即可。第一次會跑
   `collab-init` 建立 `AGENTS.md` 等檔案，請補上「Project rules」並 commit。
4. 隨時問「現在到哪裡了？」，Claude 會用 `collab-status` 回報進度。
5. Linux 上若 agy 的 sandbox 無法使用（AppArmor 限制 user namespace），`ask-agy` 會拒絕執行並說明
   解法，由你決定。
6. 暫存檔放在 `~/.cache/agent-collab/<專案名>/`，可用環境變數 `COLLAB_TMP_ROOT` 改（例如外接碟；
   沒掛載時工具會直接報錯停止）。

授權：MIT，見 [LICENSE](LICENSE)。
