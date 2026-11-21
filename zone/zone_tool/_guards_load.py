"""The test guards' state of a worktree, read from its git dir."""
import json

from zone_tool.constants import GUARD_FILE
from zone_tool.git_dir import git_dir


def _guards_load(root):
    p = git_dir(root) / GUARD_FILE
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return {"checks": {}, "whole": {}, "grants": {}, "log": []}
