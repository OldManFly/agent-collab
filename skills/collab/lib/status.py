#!/usr/bin/env python3
"""collab-status backend: status.py <main checkout> <project temp dir>."""
import os, re, subprocess, sys, time

proj, tmp = sys.argv[1], sys.argv[2]
now = time.time()


def dur(s):
    s = int(s)
    return f"{s // 3600}h{s % 3600 // 60:02d}m" if s >= 3600 else f"{s // 60}m{s % 60:02d}s"


def alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, ValueError):
        return False


def last_line(path):
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 8192))
            lines = [l.strip() for l in f.read().decode("utf-8", "replace").splitlines() if l.strip()]
        return lines[-1][:110] if lines else ""
    except OSError:
        return ""


runs = []
rdir = os.path.join(tmp, "collab", "runs")
for name in os.listdir(rdir) if os.path.isdir(rdir) else []:
    if name.startswith("."):
        continue
    r = {}
    for line in open(os.path.join(rdir, name), encoding="utf-8", errors="replace"):
        k, _, v = line.rstrip("\n").partition("=")
        r[k] = v
    if "start" in r:
        runs.append(r)
runs.sort(key=lambda r: float(r["start"]))

print(f"== helper runs ({tmp})")
active = [r for r in runs if "end" not in r]
recent = [r for r in runs if "end" in r and now - float(r["end"]) < 24 * 3600][-8:]
if not active and not recent:
    print("  none in the last 24 h")
for r in active:
    el = dur(now - float(r["start"]))
    if alive(r.get("pid")):
        size = os.path.getsize(r["log"]) if os.path.exists(r.get("log", "")) else 0
        print(f"  RUNNING  {r['task']:<18} {r['agent']:<5} {r['mode']:<6} {el:>8}  log {size // 1024} KB")
        ll = last_line(r.get("log", ""))
        if ll and r["agent"] == "codex":
            print(f"           last: {ll}")
    else:
        print(f"  DIED     {r['task']:<18} {r['agent']:<5} {r['mode']:<6} after {el}  (no exit record) log {r.get('log')}")
for r in recent:
    ok = r.get("rc") == "0" and os.path.exists(r.get("out", "")) and os.path.getsize(r["out"]) > 0
    ago = dur(now - float(r["end"]))
    took = dur(float(r["end"]) - float(r["start"]))
    print(f"  {'done' if ok else 'FAILED':<8} {r['task']:<18} {r['agent']:<5} {r['mode']:<6} {took:>8}  {ago} ago  "
          + (r["out"] if ok else f"rc={r.get('rc')} log {r.get('log')}"))

print("== worktrees")
try:
    wl = subprocess.run(["git", "-C", proj, "worktree", "list", "--porcelain"], capture_output=True, text=True).stdout
    wts = [l[9:] for l in wl.splitlines() if l.startswith("worktree ")]
    for wt in wts[1:]:
        st = subprocess.run(["git", "-C", wt, "status", "--porcelain"], capture_output=True, text=True).stdout
        br = subprocess.run(["git", "-C", wt, "branch", "--show-current"], capture_output=True, text=True).stdout.strip()
        n = len([l for l in st.splitlines() if l.strip()])
        print(f"  {wt}  [{br}]  {n} changed file(s)")
        added = subprocess.run(["git", "-C", wt, "diff", "HEAD", "--name-only", "--diff-filter=A"],
                               capture_output=True, text=True).stdout.split("\n")
        links = [a for a in added if a and os.path.islink(os.path.join(wt, a))]
        if links:
            print(f"    WARNING: symlink(s) added to the index, would be committed: {', '.join(links[:5])}"
                  f" — git rm --cached them (worktree links must never be committed)")
    if len(wts) <= 1:
        print("  (main checkout only)")
except OSError:
    print("  git not available")

print("== open tasks (collab/TASKS.md)")
tf = os.path.join(proj, "collab", "TASKS.md")
rows = []
if os.path.exists(tf):
    for line in open(tf, encoding="utf-8"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 5 and re.fullmatch(r"(todo|doing|review|blocked)", cells[4]):
            rows.append(f"  {cells[0]:<6} {cells[4]:<7} {cells[2]:<6} {cells[1][:80]}")
print("\n".join(rows) if rows else "  none")
