"""Save the test guards' state of a worktree to its git dir, atomically."""
import json
from pathlib import Path

from dan.zone.guard_file import GUARD_FILE


def _guards_save(root, g, *, ports):
    """Write `g` through a temp name unique to this write, then replace the guard file with it.

    O_CREAT|O_EXCL never writes through a planted file or symlink; mode 0o666 lets the umask give the file
    the mode a plain write would. Callers hold guards_lock; taking it here would deadlock them.
    """
    p = Path(ports.git.git_dir(str(root))) / GUARD_FILE
    ports.files.write_atomic(p, json.dumps(g, indent=1) + "\n")
