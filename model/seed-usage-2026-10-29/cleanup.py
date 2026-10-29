"""Step 2 after the halt (2026-10-23): remove team-moot request worktrees that no open
ledger row names (branches kept; uncommitted work is on snap/halt-20261022/ branches),
then delete build trees (cargo-target, .build) in every worktree that stays.
Usage: cleanup.py [--go]   (default: dry run)"""
import glob, json, os, re, shutil, subprocess, sys
os.environ["PATH"] = "/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:" + os.environ.get("PATH", "")
GO = "--go" in sys.argv
R = "/Users/bob/devlop/team-moot"
STORE = R + "/exchange/mootx01-ee-integration-exchange"
U = "/Users/bob/devlop/codeteam/scratchpad/usage"
snaps = {s["path"] for s in json.load(open(U + "/snapshots.json")) if "commit" in s}
inv = json.load(open(U + "/inventory.json"))
# worktrees named by any open ledger row (closed rows live in .ledger-closed)
named = set()
for led in glob.glob(R + "/workcrews/*/*/.ledger.md"):
    for line in open(led, errors="ignore"):
        parts = [p.strip() for p in line.split("·")]
        if len(parts) != 3:
            continue
        for tok in parts[2].split(","):
            b = os.path.basename(tok.strip())
            if re.fullmatch(r"a[0-9a-f]{16}", b):
                b = "agent-" + b
            if b.startswith("agent-"):
                named.add(b)
def git(*a):
    return subprocess.run(["git", "-C", STORE, *a], capture_output=True, text=True)
removed, kept, problems = [], [], []
for x in inv:
    p = os.path.join(R, x["path"])
    req = "/requests/" in x["path"] or "/.claude/worktrees/" in x["path"]
    if not req or os.path.basename(p) in named:
        kept.append(p)
        continue
    dirty = x["tracked"] or x["untracked"]
    if dirty and x["path"] not in snaps:
        problems.append((p, "dirty and no snapshot"))
        kept.append(p)
        continue
    if GO:
        if x["locked"]:
            git("worktree", "unlock", p)
        r = git("worktree", "remove", "--force", p)
        if r.returncode:
            problems.append((p, r.stderr.strip()[-200:]))
            kept.append(p)
            continue
    removed.append(p)
cleaned = 0
for p in kept:
    if not os.path.isdir(p):
        continue
    found = subprocess.run(["find", p, "(", "-name", "cargo-target", "-o", "-name", ".git", "-o", "-name", "graft", ")", "-prune", "-o",
                            "-type", "d", "-name", ".build", "-prune", "-print"], capture_output=True, text=True).stdout.split("\n")
    targets = [os.path.join(p, "cargo-target")] + [d for d in found if d]
    for d in targets:
        if os.path.isdir(d) and not os.path.islink(d):
            cleaned += 1
            if GO:
                shutil.rmtree(d, ignore_errors=True)
for dd in glob.glob(os.path.expanduser("~/Library/Developer/Xcode/DerivedData/Mootx01-*")):
    cleaned += 1
    if GO:
        shutil.rmtree(dd, ignore_errors=True)
if GO:
    git("worktree", "prune")
print(("REMOVED" if GO else "would remove"), len(removed), "request worktrees;", "kept", len(kept), ";", ("cleaned" if GO else "would clean"), cleaned, "build trees; named by open rows:", len(named))
for p, why in problems:
    print("PROBLEM", p.replace(R + "/", ""), why)
json.dump(dict(removed=removed, kept=kept, problems=problems), open(U + ("/cleanup-done.json" if GO else "/cleanup-dry.json"), "w"), indent=1)
