"""Read-only inventory of team-moot after the unclean stop (2026-10-22 23:30)."""
import subprocess, json, os, glob
R = "/Users/bob/devlop/team-moot"
def g(d, *a):
    r = subprocess.run(["git", "-C", d, *a], capture_output=True, text=True); return r.stdout.strip()
rows = []
wts = g(R + "/exchange/mootx01-ee-integration-exchange", "worktree", "list", "--porcelain").split("\n\n")
for blk in wts:
    kv = dict(l.split(" ", 1) if " " in l else (l, "") for l in blk.splitlines())
    p = kv.get("worktree", "")
    if not p.startswith(R) or not os.path.isdir(p): continue
    st = g(p, "status", "--porcelain", "--untracked-files=normal").splitlines()
    tracked = [l for l in st if not l.startswith("??")]; untr = [l for l in st if l.startswith("??")]
    git_d = g(p, "rev-parse", "--absolute-git-dir")
    midop = [x for x in ("MERGE_HEAD", "REBASE_HEAD", "CHERRY_PICK_HEAD", "rebase-merge", "rebase-apply", "index.lock") if os.path.exists(os.path.join(git_d, x))]
    build = [b for b in ("cargo-target",) if os.path.isdir(os.path.join(p, b))] + [os.path.relpath(x, p) for x in glob.glob(p + "/packages/*/*/.build")]
    rows.append(dict(path=p.replace(R + "/", ""), branch=kv.get("branch", "").replace("refs/heads/", ""), locked="locked" in kv,
                     tracked=len(tracked), untracked=len(untr), midop=midop, build=build, last=g(p, "log", "-1", "--format=%cr")))
json.dump(rows, open("/Users/bob/devlop/codeteam/scratchpad/usage/inventory.json", "w"), indent=1)
procs = subprocess.run(["ps", "-axo", "pid,ppid,etime,command"], capture_output=True, text=True).stdout.splitlines()
orph = [l for l in procs if "team-moot" in l and any(k in l for k in ("cargo", "swift", "rustc", "moot-test", "xcodebuild", "make"))]
open("/Users/bob/devlop/codeteam/scratchpad/usage/orphans.txt", "w").write("\n".join(orph))
print("done", len(rows), "worktrees,", len(orph), "build/test processes")
