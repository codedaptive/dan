"""Save the test guards' state of a worktree to its git dir, atomically."""
import json
import os
import secrets

from zone_tool._guards_load import GUARD_FILE
from zone_tool.git_dir import git_dir


def _guards_save(root, g):
    """Write `g` through a temp name unique to this write, then replace the guard file with it.

    O_EXCL|O_NOFOLLOW never writes through a planted file or symlink; mode 0o666 lets the umask give the file
    the mode a plain write would. Callers hold guards_lock; taking it here would deadlock them.
    """
    p = git_dir(root) / GUARD_FILE
    tmp = p.with_name(f".{GUARD_FILE}.{os.getpid()}.{secrets.token_hex(8)}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o666)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps(g, indent=1) + "\n")
        os.replace(tmp, p)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
