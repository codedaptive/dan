"""The decoded lines of a transcript's tail."""
import os


def _tail_lines(path, tail):
    """Read decoded lines from the transcript tail, or None when the file cannot be read."""
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            f.seek(max(0, size - tail))
            return f.read().decode("utf-8", "ignore").splitlines()
    except OSError:
        return None
