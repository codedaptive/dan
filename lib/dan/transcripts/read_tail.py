"""Bounded transcript reads for sessions, helpers and the scheduler."""
from dan.transcripts.tail import tail_lines


def read_tail(files, path, size):
    """None denotes an unreadable file, distinct from an empty tail."""
    try:
        offset = max(0, files.info(path).size - size)
        return tail_lines(files.read_bytes(path, offset=offset))
    except OSError:
        return None
