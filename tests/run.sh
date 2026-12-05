#!/usr/bin/env bash
# tests/run.sh — regression tests for the collab tools (no codex/agy needed; needs git, python3, cc, make).
# Everything happens in a throwaway directory; COLLAB_TMP_ROOT points there too.
set -uo pipefail
K=${COLLAB_KIT_BIN:-$(cd "$(dirname "$0")/../skills/collab/bin" && pwd -P)}   # override to test a copy
T=$(mktemp -d "${TMPDIR:-/tmp}/collab-test.XXXXXX"); trap 'rm -rf "$T"' EXIT
export COLLAB_TMP_ROOT=$T/ctmp GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
pass=0; fail=0
ok()   { echo "ok   - $1"; pass=$((pass + 1)); }
bad()  { echo "FAIL - $1"; fail=$((fail + 1)); }
check() { if eval "$2"; then ok "$1"; else bad "$1"; fi; }

# --- fixture: a tiny C project with a test harness, plus an untracked "vendor" build input ----------
R=$T/repo; mkdir -p "$R/vendor" && cd "$R" || exit 1
git init -q -b main . && git config user.email t@t && git config user.name t
cat > a.c <<'EOF'
int add(int a, int b) { return a + b; }
EOF
cat > t.c <<'EOF'
#include <stdio.h>
int add(int a, int b);
int main(void) {
  if (add(2, 3) != 5) { printf("test_add   FAIL t.c:4: add(2,3) == 5 (%d != 5)\n", add(2, 3)); return 1; }
  printf("test_add   ok\n"); return 0;
}
EOF
printf 'CFLAGS=-Wall -Wextra -Werror\ntest: t\n\t./t\nt: t.o a.o\n\t$(CC) -o $@ $^\n%%.o: %%.c\n\t$(CC) $(CFLAGS) -c $< -o $@\n' > Makefile
printf 't\n*.o\n' > .gitignore
echo "vendored" > vendor/lib.h
git add -A && git reset -q vendor && git commit -qm init
"$K/collab-init" . >/dev/null
echo "vendor   # untracked build input" >> .collab/worktree-links.txt
git add -A && git reset -q vendor && git commit -qm collab

wt=$("$K/collab-worktree" new codex T1 2>/dev/null)
check "worktree link created"                   '[ -L "$wt/vendor" ]'
check "link invisible to git status"            '! git -C "$wt" status --porcelain | grep -q vendor'
check "main checkout still clean"               '[ -z "$(git -C "$R" status --porcelain)" ]'

# --- problem 1: restored files must get a fresh mtime (no stale mutant objects) ------------------
cat > "$T/spec1" <<'EOF'
## M1 add subtracts
file: a.c
<<<<
int add(int a, int b) { return a + b; }
====
int add(int a, int b) { return a - b; }
>>>>
EOF
out=$("$K/collab-mutate" -C "$wt" "$T/spec1" -- make -s test 2>&1)
check "real C test failure is CAUGHT"           'grep -q "^CAUGHT *M1" <<<"$out"'
check "restored source newer than its object"   '[ "$wt/a.c" -nt "$wt/a.o" ]'
check "make passes after mutation run"          'make -s -C "$wt" test >/dev/null 2>&1'

# --- problem 2: verdicts ---------------------------------------------------------------------------
cat > "$T/spec2" <<'EOF'
## M2 unused parameter (compile error under -Werror)
file: a.c
<<<<
int add(int a, int b) { return a + b; }
====
int add(int a, int b) { return a + a; }
>>>>
EOF
out=$("$K/collab-mutate" -C "$wt" "$T/spec2" -- make -s test 2>&1)
check "gcc compile error is CRASH, not CAUGHT"  'grep -q "^CRASH *M2" <<<"$out"'
v() { "$K/collab-mutate" -C "$wt" --no-baseline "$T/spec1" -- bash -c "$1" 2>&1 | awk '/M1/{print $1}'; }
check "'x.c:3:5: error:' rc=2 -> CRASH"         '[ "$(v "echo x.c:3:5: error: unused parameter; exit 2")" = CRASH ]'
check "'name  FAIL t.c:98:' rc=1 -> CAUGHT"     '[ "$(v "echo \"test_a   FAIL tests/host/t.c:98: a == b (0 != 1)\"; exit 1")" = CAUGHT ]'
check "unrecognised failure -> not CAUGHT"      '[ "$(v "echo something odd; exit 1")" = UNCLEAR ]'
check "command not found -> CRASH"              '[ "$(v "no_such_tool_xyz")" = CRASH ]'
check "pass -> MISSED"                          '[ "$(v true)" = MISSED ]'
check "custom --fail-pattern"                   '[ "$("$K/collab-mutate" -C "$wt" --no-baseline --fail-pattern "^XX BAD" "$T/spec1" -- bash -c "echo XX BAD; exit 1" | awk "/M1/{print \$1}")" = CAUGHT ]'
check "worktree clean after mutation runs"      '[ -z "$(git -C "$wt" status --porcelain)" ]'

# --- problem 3: review must not mark worktree links intent-to-add; rm must work without --force ---
echo 'int mul(int a, int b) { return a * b; }' > "$wt/b.c"
ln -s /etc/hostname "$wt/stray-link"
err=$(bash -c ". '$K/collab-paths'; collab_paths '$wt'; collab_review_prompt T1-review '$wt' HEAD" 2>&1 >/dev/null)
check "review marks new file intent-to-add"     'git -C "$wt" diff --name-only | grep -qx b.c'
check "review skips the worktree link"          '! grep -q vendor <<<"$err" && ! git -C "$wt" ls-files | grep -q vendor'
check "review skips other symlinks"             '! git -C "$wt" ls-files | grep -q stray-link'
rm "$wt/stray-link"
check "git add -A never stages the link"        '(cd "$wt" && git add -A && ! git diff --cached --name-only | grep -q vendor)'
git -C "$wt" commit -qm "add mul"
"$K/collab-worktree" rm codex T1 >/dev/null 2>&1
check "rm succeeds without --force"             '[ ! -d "$wt" ]'
check "link target in main untouched"           '[ -f "$R/vendor/lib.h" ]'

# legacy damage: a link already marked intent-to-add (older kit) is cleaned up by rm
wt2=$("$K/collab-worktree" new codex T2 2>/dev/null)
git -C "$wt2" add -N -f vendor
"$K/collab-worktree" rm codex T2 >/dev/null 2>&1
check "rm cleans an intent-to-add link"         '[ ! -d "$wt2" ]'

echo "passed $pass, failed $fail"
[ $fail -eq 0 ]
