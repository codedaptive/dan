"""_tail_window: a transcript's tail records and state verdicts, kept by byte offset across reads."""
import os

from dan.transcripts.window import parse_window
from ._read_new import TAIL


def _pread(fd, size, offset):
    """Read size bytes at offset, or through EOF; a short nonempty pread is not EOF."""
    chunks = []
    while size:
        chunk = os.pread(fd, size, offset)
        if not chunk:
            break
        chunks.append(chunk)
        offset += len(chunk)
        size -= len(chunk)
    return b"".join(chunks)


def _window_bytes(path, st, window):
    """(tail bytes including their preceding byte, reset): read appends with raw fd I/O unless rebuilding."""
    reset = (not window or window["inode"] != st.st_ino or st.st_size < window["offset"]
             or st.st_size - window["offset"] > TAIL)
    fd = os.open(path, os.O_RDONLY)
    try:
        if not reset:
            # Transcripts are append-only; checking up to 32 bytes is a cheap guard against rewrites near the
            # read offset, not arbitrary earlier edits. Keep one byte before TAIL to recognise a whole first line.
            check = window["data"][-32:]
            reset = _pread(fd, len(check), window["offset"] - len(check)) != check
            if not reset:
                return (window["data"] + _pread(fd, st.st_size - window["offset"], window["offset"]))[-(TAIL + 1):], False
        start = max(0, st.st_size - TAIL - 1)
        return _pread(fd, st.st_size - start, start), True
    finally:
        os.close(fd)


def _tail_window(path, st, window=None):
    """Extend or rebuild a TAIL records/state window; an unreadable tail has no records and state '?'."""
    try:
        data, reset = _window_bytes(path, st, window)
    except OSError:
        return {"inode": None, "offset": st.st_size, "data": b"", "next": st.st_size,
                "lines": [], "records": [], "state": "?"}
    return parse_window(data, st.st_ino, st.st_size, TAIL, None if reset else window)
