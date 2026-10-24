#!/usr/bin/env python3
"""WorktreeCreate (global): where agent worktrees go.

Team sessions (the repo is a bare store under ~/devlop/.repos, or the session runs
under ~/devlop/team-*): <parent of the session's worktree>/requests/<name>, so for a
lane ~/devlop/team-<x>/workcrews/<lane>/requests/<name>. Claude Code's default
(<repo>/.claude/worktrees) put them inside the store: 88 worktrees, 118 GB on
2026-10-21. Everything else: Claude Code's default place, <toplevel>/.claude/worktrees/<name>.
Same branch name (worktree-<name>), from the session's HEAD. Prints only the path."""
import json, os, subprocess, sys
from pathlib import Path
os.environ["PATH"] = "/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:" + os.environ.get("PATH", "")
HOME = Path.home()
data = json.load(sys.stdin)
name = str(data.get("name") or "").strip().replace("/", "-")
cwd = data.get("cwd") or os.getcwd()
if not name:
    sys.exit("worktree-create: no name in the hook input")
g = lambda *a: subprocess.run(["git", "-C", cwd, *a], capture_output=True, text=True).stdout.strip()
top = g("rev-parse", "--show-toplevel")
if not top:
    sys.exit(f"worktree-create: {cwd} is not in a git worktree")
common = Path(g("rev-parse", "--path-format=absolute", "--git-common-dir"))
team = str(common).startswith(str(HOME / "devlop/.repos")) or str(Path(top).resolve()).startswith(str(HOME / "devlop")) and "/team-" in top
# A lead already in <lane>/requests/<x> spawning its own worktree agent: its sibling,
# <lane>/requests/<name>, not <lane>/requests/requests/<name> (seen 2026-10-22).
base = Path(top).parent
if base.name == "requests":
    base = base.parent
dest = (base / "requests" / name) if team else (Path(top) / ".claude" / "worktrees" / name)
dest.parent.mkdir(parents=True, exist_ok=True)
head = g("rev-parse", "HEAD")
r = subprocess.run(["git", "-C", top, "worktree", "add", "-b", f"worktree-{name}", str(dest), head], capture_output=True, text=True)
if r.returncode:
    sys.stderr.write(r.stderr)
    sys.exit(f"worktree-create: git worktree add failed for {dest}")
mark = common / "worktree-hook"; mark.mkdir(exist_ok=True)
(mark / name).write_text(head + "\n")
# Warm a zone lane's new worktree before the lead gets it (BUILD-REBUILD 2.3, 2026-10-23):
# `make warm` copies the Rust build folder and compiles the zone's tests through the
# caches, so the lead starts built and rebuilds only what it changes. Mechanical: no agent,
# no tokens. Only for a zone lane with the Swift cache switch on (team-moot on this Mac);
# a failed warm is logged and never blocks the worktree.
zone = os.environ.get("CODETEAM_ZONE", "")
if team and zone not in ("", ".") and os.environ.get("MOOT_SWIFT_XCODE") == "1":
    log = dest.parent / f"warm-{name}.log"
    try:
        with open(log, "w") as f:
            rc = subprocess.run(["make", "--no-print-directory", "warm"], cwd=dest, stdout=f, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, timeout=840).returncode
    except (subprocess.TimeoutExpired, OSError) as e:
        rc = f"{type(e).__name__}"
    if rc:
        sys.stderr.write(f"worktree-create: make warm ended with {rc} (see {log}); the worktree is usable, unwarmed\n")
print(dest)
