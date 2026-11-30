# agent-collab

Claude + Codex + Gemini（agy）三方協作工具組。使用者只跟 Claude 對話，由 Claude 拆任務、分派給 Codex（實作／review）與 agy（研究／交叉審查），再自己驗收、commit。

## 內容
| 路徑 | 說明 |
|---|---|
| `bin/ask-codex` | 派工給 Codex：`read`（唯讀 sandbox）／`write`（只能寫 `-C <worktree>`） |
| `bin/ask-agy` | 派工給 agy：`read`／`review`（自動用 `git diff` 組審查 prompt）／`write`；空輸出時自動接續對話 |
| `bin/collab-paths` | 共用：算出專案名與暫存路徑；外接碟沒掛載就報錯停止 |
| `bin/collab-worktree` | `new`／`rm`／`ls`：每個任務一個 git worktree，自動 symlink 未追蹤的建置輸入 |
| `bin/collab-init` | 每個專案跑一次：AGENTS.md、CLAUDE.md、collab/TASKS.md、.collab/*（不覆蓋既有檔） |
| `share/agent-collab/agy_policy.py` | agy 每次執行的權限（`--settings`，不存檔）＋查詢被拒的指令 |
| `share/agent-collab/templates/` | AGENTS.md、TASKS.md、handoff 範本 |
| `claude-skills/collab/SKILL.md` | Claude Code 的 `collab` skill（流程與踩過的坑） |
| `global-rules/collab-temp-rule.md` | 暫存檔硬性規則，寫入三份全域規則 |

## 安裝
```bash
./install.sh
```
複製到 `~/.local/bin`、`~/.local/share/agent-collab`、`~/.claude/skills/collab`；若 `~/.claude/CLAUDE.md`、`~/.codex/AGENTS.md`、`~/.gemini/config/AGENTS.md` 還沒有暫存檔規則就追加（不覆蓋）。更新後重跑即可。

需求：`claude`、`codex`、`agy`、`git`、`python3`；macOS 的 `/bin/bash` 3.2 即可。

## 暫存檔規則
所有 agent 的暫存檔都放 `/Volumes/dev_Oldman/claudeTmp/<專案名>/`（`collab/out`、`collab/logs`、`tmp`），可用 `COLLAB_TMP_ROOT` 改。磁碟區沒掛載時工具直接報錯，不會改寫到別處。

## 權限設計
- **Codex**：自帶 sandbox（macOS Seatbelt）。`read` 用 `-s read-only`，`write` 用 `-s workspace-write`＋`--add-dir` 暫存資料夾。
- **agy**：`--sandbox`＋`proceed-in-sandbox`。可讀所有檔、可上網；shell 指令只能寫工作目錄與暫存資料夾，`~/.ssh` 不可見。
  - 硬性禁止：git commit/push/reset/rebase、sudo、rm -rf、序列埠／燒錄工具、寫 git 目錄。
  - **刻意不給 `command(*)`**：`command(...)` 允許規則會讓指令在 sandbox 外執行。
- 都不使用 `--dangerously-*` 旗標。

## 驗證紀錄（2026-11-30，macOS，claude 2.1.332／codex-cli 0.172.0／agy 1.5.20）
- `ask-codex read`／`ask-agy read` smoke test 通過；Codex read-only 擋住 `touch`。
- agy sandbox：read 模式 6 項、worktree write 模式 7 項全部符合預期（寫 `~` 與主目錄被擋、`git commit` 被擋、可上網）。
- `collab-worktree new/rm`、外接碟未掛載時報錯停止 皆通過。
- 尚未實測：`ask-codex write`、`ask-agy review`、完整一輪派工→審查→合併。
