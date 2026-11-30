#!/usr/bin/env bash
# install.sh — copy the agent-collab kit into $HOME (bash 3.2 compatible). Re-run after `git pull`.
# Global rules are NOT overwritten: if the temp-file rule is missing from a global rules file, it is appended.
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd -P)
mkdir -p ~/.local/bin ~/.local/share/agent-collab ~/.claude/skills
for f in "$src"/bin/*; do install -m 755 "$f" ~/.local/bin/; done
install -m 755 "$src/share/agent-collab/agy_policy.py" ~/.local/share/agent-collab/
rm -rf ~/.local/share/agent-collab/templates && cp -R "$src/share/agent-collab/templates" ~/.local/share/agent-collab/
rm -rf ~/.claude/skills/collab && cp -R "$src/claude-skills/collab" ~/.claude/skills/
rule="$src/global-rules/collab-temp-rule.md"
for g in ~/.claude/CLAUDE.md ~/.codex/AGENTS.md ~/.gemini/config/AGENTS.md; do
  mkdir -p "$(dirname "$g")"
  if [ -f "$g" ] && grep -q 'Temporary files (multi-agent collab, hard rule)' "$g"; then echo "  rule present: $g"
  else { [ -s "$g" ] && echo; cat "$rule"; } >> "$g"; echo "  rule added:   $g"; fi
done
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) echo "NOTE: add ~/.local/bin to PATH (e.g. in ~/.zshrc)";; esac
echo "agent-collab installed. Needs: claude, codex, agy, git, python3; temp root /Volumes/dev_Oldman/claudeTmp (COLLAB_TMP_ROOT)."
