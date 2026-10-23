#!/usr/bin/env python3
"""Step 1b part 1 (BUILD-REBUILD.md): snapshot every worktree holding work exchange lacks, as
snap/rebuild-20261023/<lane>/<worktree>. Uncommitted changes go into a commit built in a
temporary index (the worktree and its real index are not touched); a worktree with only
commits gets a branch on its HEAD. Writes snapshot-2026-10-23.json with what each holds."""
import json, os, re, shutil, subprocess, tempfile
from pathlib import Path
X = os.path.expanduser("~/devlop/team-moot/exchange/mootx01-ee-integration-exchange")
R = Path(os.path.expanduser("~/devlop/codeteam/scratchpad/rebuild"))
NOISE = [":(exclude,glob)**/.ledger.md", ":(exclude,glob)**/.ledger-closed", ":(exclude,glob)**/.comment-review",
         ":(exclude,glob)**/.lead-active", ":(exclude,glob)**/.perkins-scratch", ":(exclude,glob)**/.test-record*.json",
         ":(exclude,glob)**/cargo-target/**", ":(exclude,glob)**/.build/**", ":(exclude,glob)**/DerivedData/**",
         ":(exclude,glob)**/graft/**", ":(exclude,glob)**/__pycache__/**", ":(exclude,glob)**/.swiftpm/**"]
def git(*a, cwd=X, env=None, check=True):
    r = subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, env=env)
    if check and r.returncode: raise RuntimeError(f"git {' '.join(a[:3])}: {r.stderr.strip()}")
    return r.stdout.strip()
rows = json.loads((R / "unlanded-2026-10-23.json").read_text())
noise = re.compile(r"(^|/)(\.build|cargo-target|DerivedData|graft|__pycache__|\.swiftpm)(/|$)|\.test-record|\.ledger\.md$|\.ledger-closed$|\.comment-review$|\.lead-active$|\.perkins-scratch$")
done = []
for r in rows:
    if r["kind"] != "worktree" or r.get("missing"): continue
    path = r["path"]; unc = [f for f in r.get("uncommitted") or [] if not noise.search(f)]
    if not unc and not r.get("committed_unlanded"): continue
    m = re.search(r"/workcrews/([^/]+)/", path); lane = m.group(1) if m else "other"
    name = f"snap/rebuild-20261023/{lane}/{Path(path).name}"
    head = git("rev-parse", "HEAD", cwd=path)
    target = head
    if unc:
        idx = Path(git("rev-parse", "--git-path", "index", cwd=path))
        idx = idx if idx.is_absolute() else Path(path) / idx
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / "index"; shutil.copy2(idx, tmp)
            env = dict(os.environ, GIT_INDEX_FILE=str(tmp))
            git("add", "-A", "--", ".", *NOISE, cwd=path, env=env)
            tree = git("write-tree", cwd=path, env=env)
        msg = f"snapshot 2026-10-23 before the build rebuild: uncommitted work in {path} on {r.get('branch') or 'detached HEAD'}"
        target = git("-c", "user.name=codeteam-rebuild", "-c", "user.email=rebuild@local", "commit-tree", tree, "-p", head, "-m", msg, cwd=path)
    git("update-ref", f"refs/heads/{name}", target, cwd=path)
    done.append({"branch": name, "worktree": path, "lane": lane, "from": r.get("branch"), "head": head,
                 "snapshot": target, "uncommitted_files": len(unc), "unlanded_files": len(r.get("committed_unlanded") or [])})
(R / "snapshot-2026-10-23.json").write_text(json.dumps(done, indent=1))
print(f"snapshots made: {len(done)} ({sum(1 for d in done if d['uncommitted_files'])} with uncommitted work)")
