#!/usr/bin/env python3
"""WorktreeRemove: remove a worktree made by worktree-create.py only when it holds
nothing: no uncommitted files and no commits beyond the commit it was cut from.
Anything else stays for codeteam's sweep, which removes it once its work is
accepted on exchange (or retires it with its request)."""
import json, os, subprocess, sys
from pathlib import Path
os.environ["PATH"] = "/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:" + os.environ.get("PATH", "")
data = json.load(sys.stdin)
cands = [v for k, v in data.items() if isinstance(v, str) and "/requests/" in v]
if not cands:
    sys.exit(0)
path = Path(cands[0])
if not path.is_dir():
    sys.exit(0)
g = lambda *a: subprocess.run(["git", "-C", str(path), *a], capture_output=True, text=True).stdout.strip()
mark = path.parent / ".created-from" / path.name
start = mark.read_text().strip() if mark.exists() else ""
if g("status", "--porcelain") or not start or g("rev-parse", "HEAD") != start:
    sys.exit(0)        # it holds work: the sweep decides
branch = g("rev-parse", "--abbrev-ref", "HEAD")
store = g("rev-parse", "--git-common-dir")
subprocess.run(["git", "-C", store, "worktree", "remove", str(path)], capture_output=True)
if branch.startswith("worktree-"):
    subprocess.run(["git", "-C", store, "branch", "-D", branch], capture_output=True)
mark.unlink(missing_ok=True)
