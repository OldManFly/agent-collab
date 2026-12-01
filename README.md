# agent-collab

A Claude Code skill that lets **Claude lead a small team**: it splits the work, dispatches
implementation and review tasks to **Codex CLI** and research / cross-review tasks to **Gemini via
agy (Antigravity CLI)**, then verifies the results itself before committing. You only talk to Claude.

> 繁體中文說明見下方〈中文快速上手〉。

## What's inside

```
.claude-plugin/          plugin + marketplace manifest (install via /plugin)
skills/collab/
  SKILL.md               the workflow Claude follows (roles, task loop, lessons learned)
  bin/ask-codex          dispatch to Codex: read (read-only sandbox) / write (only inside -C <worktree>)
  bin/ask-agy            dispatch to agy: read / review (prompt built from git diff) / write
  bin/collab-worktree    new / rm / ls — one git worktree per task, symlinks untracked build inputs
  bin/collab-init        once per project: AGENTS.md, CLAUDE.md, collab/TASKS.md, .collab/* (never overwrites)
  bin/collab-paths       shared helper: project name + temp paths
  lib/agy_policy.py      per-session agy permissions (--settings, nothing saved) + denied-command lookup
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
re-runs tests and its own mutation checks → `ask-agy review` → triages findings → merges, cleans up
the worktree, and reports back.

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
  - On Linux, agy's sandbox may silently be unavailable (AppArmor userns restriction) — check before
    relying on it.
- Helpers never commit or push; Claude reviews and commits. No `--dangerously-*` flags are used.

Tested on macOS (claude 2.1.332, codex-cli 0.172.0, agy 1.5.20): `ask-codex read`, `ask-agy read`,
agy sandbox read/write rules, `collab-worktree new/rm`. Not yet exercised end to end: `ask-codex write`,
`ask-agy review`, a full dispatch → review → merge round.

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
4. 暫存檔放在 `~/.cache/agent-collab/<專案名>/`，可用環境變數 `COLLAB_TMP_ROOT` 改（例如外接碟；
   沒掛載時工具會直接報錯停止）。

授權：MIT，見 [LICENSE](LICENSE)。
