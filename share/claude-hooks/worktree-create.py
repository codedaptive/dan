#!/usr/bin/env python3
"""WorktreeCreate: put agent worktrees in the session's own folder, not the repo store.

Without this hook Claude Code creates `isolation: "worktree"` worktrees under
<repo>/.claude/worktrees, which for our linked worktrees of the bare store at
~/devlop/.repos/mootx01-ee.git means inside the store itself (2026-10-21: 88
worktrees, 118 GB there). This hook creates the same git worktree, on the same
branch name (worktree-<name>) from the session's HEAD, at
<parent of the session's worktree>/requests/<name>: for a lane that is
~/devlop/team-moot/workcrews/<lane>/requests/<name>, outside every working tree.
Prints only the path on stdout, as Claude Code requires; anything else goes to stderr."""
import json, os, subprocess, sys
from pathlib import Path
os.environ["PATH"] = "/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:" + os.environ.get("PATH", "")
data = json.load(sys.stdin)
name = str(data.get("name") or "").strip().replace("/", "-")
cwd = data.get("cwd") or os.getcwd()
if not name:
    sys.exit("worktree-create: no name in the hook input")
top = subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
if not top:
    sys.exit(f"worktree-create: {cwd} is not in a git worktree")
head = subprocess.run(["git", "-C", top, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
dest = Path(top).parent / "requests" / name
dest.parent.mkdir(parents=True, exist_ok=True)
branch = f"worktree-{name}"
r = subprocess.run(["git", "-C", top, "worktree", "add", "-b", branch, str(dest), head], capture_output=True, text=True)
if r.returncode:
    sys.stderr.write(r.stderr)
    sys.exit(f"worktree-create: git worktree add failed for {dest}")
(dest.parent / ".created-from").mkdir(exist_ok=True)
(dest.parent / ".created-from" / name).write_text(head + "\n")
print(dest)
