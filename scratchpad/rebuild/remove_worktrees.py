#!/usr/bin/env python3
"""Step 1b part 2 (BUILD-REBUILD.md), approved by Bob 2026-10-23: remove the 123 lane,
request-lead and gate-scratch worktrees of the moot repo. Snapshots were made and checked
first (snapshot-2026-10-23.json). Every removal is logged."""
import json, os, re, subprocess, time
from pathlib import Path
X = os.path.expanduser("~/devlop/team-moot/exchange/mootx01-ee-integration-exchange")
R = Path(os.path.expanduser("~/devlop/codeteam/scratchpad/rebuild"))
H = os.path.expanduser("~")
paths = [l.split(" ", 1)[1] for l in subprocess.run(["git", "worktree", "list", "--porcelain"], cwd=X,
         capture_output=True, text=True).stdout.splitlines() if l.startswith("worktree ")]
def remove_this(p):
    return (p.startswith(f"{H}/devlop/team-moot/workcrews/") or "/.repos/mootx01-ee.git/.claude/worktrees/" in p
            or p == f"{H}/devlop/team-moot/integration/Nagatha/scratchpad/wtH")
snapped = {s["worktree"] for s in json.loads((R / "snapshot-2026-10-23.json").read_text())}
work = {r["path"] for r in json.loads((R / "unlanded-2026-10-23.json").read_text())
        if r["kind"] == "worktree" and (r.get("committed_unlanded") or [f for f in r.get("uncommitted") or []
        if not re.search(r"(^|/)(\.build|cargo-target|DerivedData|graft|__pycache__|\.swiftpm)(/|$)|\.test-record|\.ledger\.md$|\.ledger-closed$|\.comment-review$|\.lead-active$|\.perkins-scratch$", f)])}
todo = [p for p in paths if remove_this(p)]
log = (R / "remove-2026-10-23.log").open("a")
ok = fail = 0
for p in todo:
    if p in work and p not in snapped:
        log.write(f"SKIP (work but no snapshot) {p}\n"); fail += 1; continue
    r = subprocess.run(["git", "worktree", "remove", "--force", "--force", p], cwd=X, capture_output=True, text=True)
    if r.returncode == 0:
        ok += 1; log.write(f"removed {p}\n")
    else:
        fail += 1; log.write(f"FAILED {p}: {r.stderr.strip()}\n")
    log.flush()
subprocess.run(["git", "worktree", "prune"], cwd=X)
log.write(f"done {time.strftime('%H:%M:%S')}: {ok} removed, {fail} not\n"); log.close()
print(f"{len(todo)} to remove: {ok} removed, {fail} not")
