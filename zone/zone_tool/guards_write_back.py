"""Save a guard-file state loaded earlier, keeping the review rows on disk."""
import json

from zone_tool._guards_load import GUARD_FILE
from zone_tool._guards_save import _guards_save
from zone_tool.git_dir import git_dir
from zone_tool.guards_lock import guards_lock


def guards_write_back(root, g):
    """Under guards_lock, take the on-disk guard file's `reviews` list into `g`, then save `g`.

    guard_run, cmd_check and cmd_grant load the file, may run a type-check for minutes, then save; only
    record_review writes `reviews`, so taking the on-disk reviews keeps a review recorded in between, while their
    own keys save exactly as loaded and changed. A file that cannot be read, is not a JSON object or holds no
    `reviews` list leaves `g` as it is.
    """
    with guards_lock(root):
        try:
            disk = json.loads((git_dir(root) / GUARD_FILE).read_text())
        except (OSError, ValueError):
            disk = None
        if isinstance(disk, dict) and isinstance(disk.get("reviews"), list):
            g["reviews"] = disk["reviews"]
        _guards_save(root, g)
