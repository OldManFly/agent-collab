#!/usr/bin/env bash
# install.sh — install the agent-collab `collab` skill for Claude Code (bash 3.2 compatible).
#
#   ./install.sh                 copy skills/collab -> ~/.claude/skills/collab, symlink its tools into ~/.local/bin
#   ./install.sh --link          symlink the skill instead of copying (a `git pull` here updates it)
#   ./install.sh --no-bin        do not put the tools on PATH (Claude calls them by full path)
#   ./install.sh --global-rules  also append the temp-file rule to ~/.claude/CLAUDE.md,
#                                ~/.codex/AGENTS.md and ~/.gemini/config/AGENTS.md (skipped if present)
#   ./install.sh --uninstall     remove the skill and the ~/.local/bin links (global rules are left alone)
#
# Env: CLAUDE_SKILLS_DIR (default ~/.claude/skills), BIN_DIR (default ~/.local/bin),
#      COLLAB_TMP_ROOT (temp root written into the global rule; default ~/.cache/agent-collab).
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd -P)/skills/collab
skills=${CLAUDE_SKILLS_DIR:-$HOME/.claude/skills}
bindir=${BIN_DIR:-$HOME/.local/bin}
dst=$skills/collab
link=0; bin=1; rules=0; uninstall=0
for a in "$@"; do
  case $a in
    --link) link=1 ;; --no-bin) bin=0 ;; --global-rules) rules=1 ;; --uninstall) uninstall=1 ;;
    -h|--help) sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "install.sh: unknown option $a" >&2; exit 2 ;;
  esac
done

tools="ask-codex ask-agy collab-init collab-worktree collab-status collab-mutate collab-paths"
unlink_tools() {
  for t in $tools; do
    if [ -L "$bindir/$t" ] && case $(readlink "$bindir/$t") in */skills/collab/bin/$t) true ;; *) false ;; esac
    then rm "$bindir/$t"; fi
  done
}

if [ $uninstall -eq 1 ]; then
  unlink_tools
  if [ -L "$dst" ] || [ -f "$dst/SKILL.md" ]; then rm -rf "$dst"; echo "removed $dst"; fi
  echo "agent-collab uninstalled."; exit 0
fi

mkdir -p "$skills"
if [ -e "$dst" ] || [ -L "$dst" ]; then
  [ -L "$dst" ] || [ -f "$dst/SKILL.md" ] || { echo "install.sh: $dst exists and is not a skill, not touching it" >&2; exit 1; }
  rm -rf "$dst"
fi
if [ $link -eq 1 ]; then ln -s "$src" "$dst"; echo "skill linked:  $dst -> $src"
else cp -R "$src" "$dst"; echo "skill copied:  $dst"; fi
chmod 755 "$dst"/bin/* "$dst"/lib/*.py

if [ $bin -eq 1 ]; then
  mkdir -p "$bindir"
  unlink_tools
  for t in $tools; do
    if [ -e "$bindir/$t" ] && [ ! -L "$bindir/$t" ]; then echo "  skipped $bindir/$t (a different file exists)"; continue; fi
    ln -sf "$dst/bin/$t" "$bindir/$t"
  done
  echo "tools linked:  $bindir/{${tools// /,}}"
  case ":$PATH:" in *":$bindir:"*) ;; *) echo "NOTE: add $bindir to PATH (e.g. in ~/.zshrc or ~/.bashrc)";; esac
fi

if [ $rules -eq 1 ]; then
  root=${COLLAB_TMP_ROOT:-'~/.cache/agent-collab'}
  for g in ~/.claude/CLAUDE.md ~/.codex/AGENTS.md ~/.gemini/config/AGENTS.md; do
    mkdir -p "$(dirname "$g")"
    if [ -f "$g" ] && grep -q 'Temporary files (multi-agent collab, hard rule)' "$g"; then echo "  rule present: $g"
    else { [ -s "$g" ] && echo; sed "s#@TMP_ROOT@#$root#" "$src/extras/collab-temp-rule.md"; } >> "$g"; echo "  rule added:   $g"; fi
  done
fi

for c in git python3 codex agy; do
  command -v "$c" >/dev/null 2>&1 || echo "NOTE: '$c' not found on PATH (codex/agy are only needed for the helpers you use)"
done
echo "agent-collab installed. In Claude Code, ask it to use the collab skill (e.g. \"叫 codex 幫忙\" / \"get a second review from agy\")."
