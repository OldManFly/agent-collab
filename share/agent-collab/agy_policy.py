#!/usr/bin/env python3
"""Per-session agy (Antigravity CLI) permissions for agent-collab.

  agy_policy.py settings <workdir> [extra_grants_file] [tmp_dir]   -> --settings JSON
  agy_policy.py denied <since_epoch>  -> "CID <id>" + commands denied in the newest conversation since then

Policy (user decisions 2026-11-30): agy may read any file and read URLs. Shell commands run inside
agy's terminal sandbox (macOS Seatbelt): they can write only the working directory, the temp dir and
agy's default mounts (/tmp, build caches); ~/.ssh etc. are hidden. There is deliberately NO command(*)
allow rule: a `command` allow rule also lets a command run OUTSIDE the sandbox, so it would defeat it.
Requests to leave the sandbox are therefore denied in headless mode (ask-agy then resumes).
Hard denies mirror AGENTS.md: no commit/push/history rewrite, no sudo, no rm -rf, no hardware / serial
ports, no writes to the git directory. Paths in sandboxed rules must be absolute.
"""
import glob, json, os, re, sqlite3, subprocess, sys

DENY = [
    "command(git commit)", "command(git push)", "command(git reset)", "command(git rebase)",
    "command(sudo)", "command(rm -rf)",
    r"command(regex:.*(/dev/tty|/dev/cu\.|openocd|fw-loader|pyocd|esptool|minicom|picocom).*)",
]


def settings(workdir, extra_file=None, tmp_dir=None):
    allow = ["read_file(*)", "read_url(*)", "write_file(%s/)" % workdir.rstrip("/")]
    if tmp_dir:
        allow.append("write_file(%s/)" % tmp_dir.rstrip("/"))
    if extra_file and os.path.isfile(extra_file):
        for line in open(extra_file, encoding="utf-8"):
            g = line.split("#", 1)[0].strip()
            if g:
                allow.append(g)
    deny = list(DENY)
    try:  # absolute git dir (a worktree's .git is a file; its data lives in the main checkout's .git)
        gd = subprocess.run(["git", "-C", workdir, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                            capture_output=True, text=True, check=True).stdout.strip()
        if gd and os.path.isdir(gd):
            deny.append("write_file(%s/)" % gd.rstrip("/"))
    except (OSError, subprocess.CalledProcessError):
        pass
    return json.dumps({"enableTerminalSandbox": True, "toolPermission": "proceed-in-sandbox",
                       "permissions": {"allow": allow, "deny": deny}})


def denied(since):
    convs = [c for c in glob.glob(os.path.expanduser("~/.gemini/antigravity-cli/conversations/*.db"))
             if os.path.getmtime(c) >= since]
    if not convs:
        return
    db = max(convs, key=os.path.getmtime)
    print("CID", os.path.basename(db)[:-3])
    seen = set()
    for status, payload in sqlite3.connect(db).execute("select status, step_payload from steps order by idx"):
        if status not in (6, 7):          # observed: 6 = soft-denied (not allowed), 7 = denied by rule
            continue
        b = payload if isinstance(payload, bytes) else str(payload or "").encode()
        m = re.search(rb'"CommandLine":"((?:[^"\\]|\\.)*)"', b)
        if m:
            cmd = json.loads(b'"' + m.group(1) + b'"')
            if cmd not in seen:
                seen.add(cmd)
                print(cmd)


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "settings":
        print(settings(*sys.argv[2:5]))
    elif len(sys.argv) == 3 and sys.argv[1] == "denied":
        denied(float(sys.argv[2]))
    else:
        sys.exit(__doc__)
