"""_sig: a file's (mtime_ns, size), the key the deck's caches are kept under."""
import os


def _sig(path):
    """A file's (mtime_ns, size), the key the deck's caches are kept under; None when it cannot be stat'ed."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    return st.st_mtime_ns, st.st_size
