"""_sig: a file's (mtime_ns, size), the key the deck's caches are kept under."""


def _sig(ports, path):
    """A file's (mtime_ns, size), the key the deck's caches are kept under; None when it cannot be stat'ed."""
    try:
        st = ports.files.info(path)
    except OSError:
        return None
    return st.mtime_ns, st.size
