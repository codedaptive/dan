"""Save a guard-file state loaded earlier, keeping the review rows on disk."""
import errno
import sys
from contextlib import ExitStack

from dan.zone._guards_load_strict import _guards_load_strict
from dan.zone._guards_save import _guards_save
from dan.zone.guards_lock import guards_lock


def guards_write_back(root, g, *, ports):
    """Under guards_lock, take the on-disk guard file's `reviews` list into `g`, then save `g`.

    guard_run and cmd_check load the file, may run a type-check for minutes, then save; cmd_grant loads, edits and
    saves. Only record_review writes `reviews`, so taking the on-disk reviews keeps a review recorded in between,
    while their own keys save as they set them. A missing file, or one with no `reviews` list, leaves `g` as it is;
    a damaged guard file raises naming its path and is left as it is, as in record_review.
    When the lock is held past its deadline nothing is saved: the file stays as it is and one stderr line says so.
    Returns whether it saved.
    """
    with ExitStack() as held:
        try:
            held.enter_context(guards_lock(root, ports=ports))
        except OSError as error:
            if error.errno != errno.ETIMEDOUT:
                raise
            print(f"zone-tool: guard file not saved: {error}", file=sys.stderr)
            return False
        disk = _guards_load_strict(root, ports=ports)
        if isinstance(disk.get("reviews"), list):
            g["reviews"] = disk["reviews"]
        _guards_save(root, g, ports=ports)
    return True
