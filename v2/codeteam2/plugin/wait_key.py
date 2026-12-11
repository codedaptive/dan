import select
import sys


def wait_key(timeout):
    """A key pressed within timeout seconds, or None. The terminal is put in cbreak mode by caller."""
    r, _, _ = select.select([sys.stdin], [], [], timeout)
    return sys.stdin.read(1) if r else None
