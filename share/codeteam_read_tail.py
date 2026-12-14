"""Bounded transcript I/O for sessions, hooks and v2, pending the files port."""
from dan.transcripts.tail import tail_lines


def read_tail(path, size):
    """None denotes an unreadable file, distinct from an empty tail."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            end = f.tell()
            f.seek(max(0, end - size))
            return tail_lines(f.read())
    except OSError:
        return None
