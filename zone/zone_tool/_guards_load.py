"""The test guards' state of a worktree, read from its git dir."""
import json

from zone_tool.git_dir import git_dir

# The test guards' state file in a worktree's git dir. _guards_save writes it (for record_review and
# guards_write_back); the writers load it with _guards_load_strict, readers with _guards_load.
GUARD_FILE = "codeteam-test-guards.json"


def _guards_load(root):
    p = git_dir(root) / GUARD_FILE
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return {"checks": {}, "whole": {}, "grants": {}, "log": []}
