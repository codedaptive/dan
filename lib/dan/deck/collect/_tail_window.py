"""_tail_window: a transcript's tail records and state verdicts, kept by byte offset across reads."""

from dan.transcripts.window import parse_window

from ._read_new import TAIL


def _window_bytes(ports, path, st, window):
    """(tail bytes including their preceding byte, reset): read appends by byte range unless rebuilding."""
    reset = (not window or window["inode"] != st.inode or st.size < window["offset"]
             or st.size - window["offset"] > TAIL)
    def read(size, offset):
        return ports.files.read_bytes(path, offset=offset, limit=size)

    if not reset:
        # Transcripts are append-only; checking up to 32 bytes is a cheap guard against rewrites near the
        # read offset, not arbitrary earlier edits. Keep one byte before TAIL to recognise a whole first line.
        check = window["data"][-32:]
        reset = read(len(check), window["offset"] - len(check)) != check
        if not reset:
            return (window["data"] + read(st.size - window["offset"], window["offset"]))[-(TAIL + 1):], False
    start = max(0, st.size - TAIL - 1)
    return read(st.size - start, start), True


def _tail_window(ports, path, st, window=None):
    """Extend or rebuild a TAIL records/state window; an unreadable tail has no records and state '?'."""
    try:
        data, reset = _window_bytes(ports, path, st, window)
    except OSError:
        return {"inode": None, "offset": st.size, "data": b"", "next": st.size,
                "lines": [], "records": [], "state": "?"}
    return parse_window(data, st.inode, st.size, TAIL, None if reset else window)
