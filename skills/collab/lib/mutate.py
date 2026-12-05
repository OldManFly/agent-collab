#!/usr/bin/env python3
"""collab-mutate backend (see bin/collab-mutate for usage)."""
import argparse, hashlib, json, os, re, shutil, signal, subprocess, sys, time

# Verdict order: a recognised test failure -> CAUGHT; else a build/import/tool error -> CRASH;
# else (command failed for an unrecognised reason) -> UNCLEAR. Never default to CAUGHT.
# Extend per project with --fail-pattern / --crash-pattern.
REAL_FAIL = (
    r"^FAILED \S+::"                          # pytest
    r"|^FAIL: \S"                              # unittest
    r"|^ERROR: \S+ \((?!unittest\.loader\._FailedTest)"  # unittest error inside a test
    r"|^--- FAIL"                               # go test
    r"|^not ok "                                # TAP
    r"|^\[  FAILED  \] \S"                     # googletest
    r"|^test \S+ \.\.\. FAILED"                # cargo test
    r"|\bFAIL \S+:\d+:"                         # minimal C harnesses: "name  FAIL tests/x.c:98: ..."
    r"|:\d+:\w+:FAIL\b"                         # Unity
    r"|^\S.*:\d+: FAILED:$"                      # Catch2
)
CRASH = (
    r"SyntaxError|IndentationError|ImportError|ModuleNotFoundError"
    r"|error collecting|errors? during collection|INTERNALERROR|no tests ran"
    r"|^\S+:\d+:(\d+:)? (fatal )?error:"         # gcc / clang
    r"|\bfatal error:|collect2: error|error: linker command failed|ld: .*undefined"
    r"|undefined reference|cannot find symbol|error C\d{4}:|^error\[E\d+\]|error TS\d+:"
    r"|error: could not compile|\[build failed\]|No rule to make target"
    r"|command not found|Permission denied"
)
FAIL_PAT = re.compile(r"^(FAILED |FAIL[: ]|ERROR |not ok |--- FAIL|E +AssertionError|AssertionError)|\bFAIL \S+:\d+:")


def parse_spec(path):
    muts, cur, fname, state, old, new = [], None, None, None, [], []
    for n, line in enumerate(open(path, encoding="utf-8").read().split("\n"), 1):
        if state == "old":
            if line == "====":
                state = "new"
            else:
                old.append(line)
            continue
        if state == "new":
            if line == ">>>>":
                if cur is None or fname is None:
                    sys.exit(f"{path}:{n}: block before '## <id>' / 'file:'")
                cur["edits"].append((fname, "\n".join(old), "\n".join(new)))
                state, old, new = None, [], []
            else:
                new.append(line)
            continue
        if line.startswith("## "):
            mid, _, label = line[3:].strip().partition(" ")
            cur = {"id": mid, "label": label.strip(), "edits": []}
            muts.append(cur)
            fname = None
        elif line.startswith("file:"):
            fname = line[5:].strip()
        elif line == "<<<<":
            state = "old"
        elif line.strip() and not line.startswith("#"):
            sys.exit(f"{path}:{n}: unexpected line outside a block: {line!r}")
    if state:
        sys.exit(f"{path}: unterminated <<<< block")
    for m in muts:
        if not m["edits"]:
            sys.exit(f"{path}: mutation {m['id']} has no edits")
    return muts


def run(cmd, cwd, timeout):
    t = time.time()
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, errors="replace")
        return p.returncode, p.stdout + p.stderr, time.time() - t
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"") + (e.stderr or b"")
        return None, out.decode("utf-8", "replace") if isinstance(out, bytes) else out, time.time() - t


def first_failure(out):
    for line in out.splitlines():
        if FAIL_PAT.match(line.strip()):
            return line.strip()[:120]
    lines = [l.strip() for l in out.splitlines() if l.strip()]
    return lines[-1][:120] if lines else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--tmp", required=True)
    ap.add_argument("--only")
    ap.add_argument("--timeout", type=float, default=900)
    ap.add_argument("--no-baseline", action="store_true")
    ap.add_argument("--restore", action="store_true")
    ap.add_argument("--fail-pattern", action="append", default=[], help="extra regex for a real test failure")
    ap.add_argument("--crash-pattern", action="append", default=[], help="extra regex for a build/tool error")
    ap.add_argument("spec", nargs="?")
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    wd = a.dir
    real_fail = re.compile("|".join([REAL_FAIL] + a.fail_pattern), re.M)
    crash_pat = re.compile("|".join([CRASH] + a.crash_pattern), re.M | re.I)
    bdir = os.path.join(a.tmp, "mutate-backup-" + hashlib.sha1(wd.encode()).hexdigest()[:10])
    manifest = os.path.join(bdir, "manifest.json")

    def restore():
        if not os.path.exists(manifest):
            return []
        files = json.load(open(manifest))
        for rel, bk in files.items():
            dst = os.path.join(wd, rel)
            shutil.copyfile(bk, dst)   # content only: keep a fresh mtime so make & co. rebuild it
            os.utime(dst, None)
        shutil.rmtree(bdir)
        return list(files)

    if a.restore:
        r = restore()
        print("restored: " + (", ".join(r) if r else "nothing to restore"))
        return 0
    if os.path.exists(manifest):
        sys.exit(f"collab-mutate: a previous run in {wd} did not finish; run: collab-mutate --restore -C {wd}")
    cmd = a.cmd[1:] if a.cmd[:1] == ["--"] else a.cmd
    if not a.spec or not cmd:
        sys.exit("usage: collab-mutate [-C dir] [--only M1,M3] [--timeout SEC] SPEC -- test command...")
    muts = parse_spec(a.spec)
    if a.only:
        want = set(a.only.split(","))
        muts = [m for m in muts if m["id"] in want]
    if not muts:
        sys.exit("collab-mutate: no mutations selected")

    if not a.no_baseline:
        rc, out, t = run(cmd, wd, a.timeout)
        if rc != 0:
            print(f"BASELINE FAILS (rc={rc}, {t:.0f}s): {first_failure(out)}\nfix the tests before mutating.")
            return 2
        print(f"baseline passes ({t:.0f}s)")

    def on_signal(sig, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, on_signal)

    results = []
    for m in muts:
        files = {}
        try:
            # apply edits in order, checking each `old` is unique at that point
            texts, err = {}, None
            for rel, old, new in m["edits"]:
                p = os.path.join(wd, rel)
                if rel not in texts:
                    if not os.path.isfile(p):
                        err = f"no such file {rel}"
                        break
                    texts[rel] = open(p, encoding="utf-8").read()
                c = texts[rel].count(old)
                if c != 1:
                    err = f"'old' occurs {c}x in {rel}"
                    break
                texts[rel] = texts[rel].replace(old, new)
            if err:
                results.append((m, "SPEC-ERROR", err))
                print(f"SPEC-ERROR {m['id']:<6} {m['label']}  — {err}", flush=True)
                continue
            os.makedirs(bdir, exist_ok=True)
            for i, rel in enumerate(texts):
                bk = os.path.join(bdir, f"{i}.orig")
                shutil.copy2(os.path.join(wd, rel), bk)
                files[rel] = bk
            json.dump(files, open(manifest, "w"))
            for rel, txt in texts.items():
                with open(os.path.join(wd, rel), "w", encoding="utf-8") as f:
                    f.write(txt)
                os.utime(os.path.join(wd, rel), None)
            rc, out, t = run(cmd, wd, a.timeout)
        finally:
            restore()
        if rc is None:
            verdict = "TIMEOUT"
        elif rc == 0:
            verdict = "MISSED"
        elif real_fail.search(out):
            verdict = "CAUGHT"
        elif crash_pat.search(out):
            verdict = "CRASH"
        else:
            verdict = "UNCLEAR"
        detail = ""
        if verdict == "CAUGHT":
            detail = next((l.strip()[:120] for l in out.splitlines() if real_fail.search(l)), "")
        elif verdict == "CRASH":
            detail = next((l.strip()[:120] for l in out.splitlines() if crash_pat.search(l)), "")
        elif verdict in ("UNCLEAR", "TIMEOUT"):
            detail = f"rc={rc} " + first_failure(out)
        results.append((m, verdict, detail))
        print(f"{verdict:<10} {m['id']:<6} {m['label']}  ({t:.0f}s) {detail}", flush=True)

    counts = {}
    for _, v, _ in results:
        counts[v] = counts.get(v, 0) + 1
    print("summary: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) + f"  (of {len(results)})")
    st = subprocess.run(["git", "-C", wd, "status", "--porcelain"], capture_output=True, text=True).stdout
    print("worktree after run (git status --porcelain):\n" + (st.rstrip() or "  clean"))
    return 0 if counts.get("CAUGHT", 0) == len(results) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit("collab-mutate: interrupted (files restored)")
