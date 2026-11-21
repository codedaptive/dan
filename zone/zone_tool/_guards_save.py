"""Save the test guards' state of a worktree to its git dir, atomically."""
import json
import os

from zone_tool._guards_load import GUARD_FILE
from zone_tool.git_dir import git_dir


def _guards_save(root, g):
    p = git_dir(root) / GUARD_FILE
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(g, indent=1) + "\n")
    os.replace(tmp, p)
