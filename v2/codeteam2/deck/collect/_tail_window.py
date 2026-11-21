"""_tail_window: a transcript's tail records and state verdicts, kept by byte offset across reads."""
import json
import os

from ...scheduler import _record_state
from ._parse_lines import _parse_lines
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


def _line_state(raw, records=()):
    """The newest scheduler verdict among decoded splitlines pieces, including unfinished or cut lines."""
    pieces = raw.decode("utf-8", "ignore").splitlines()
    # A normal UTF-8 object has already been parsed for the records window. BOMs and UTF-16/32 byte JSON do not
    # have the same meaning to json.loads after UTF-8 decoding; Unicode separators can split an object apart.
    if len(pieces) == 1 and records and pieces[0].lstrip().startswith("{") and "\x00" not in pieces[0]:
        return _record_state(records[0])
    for piece in reversed(pieces):
        try:
            rec = json.loads(piece)
        except ValueError:
            continue
        if isinstance(rec, dict):
            state = _record_state(rec)
            if state is not None:
                return state
    return None


def _window_lines(data, base, cutoff, window):
    """Keep whole lines and their flat records by slicing off expired prefixes, then parse newly completed lines."""
    # The byte before the window belongs only to the boundary check. A cut fragment can supply scheduler state,
    # but is never a whole record, even if part of it parses as an object.
    begin = (data.find(b"\n") + 1 or len(data)) if cutoff else 0
    end = data.rfind(b"\n") + 1
    lines, records = [], []
    if window:
        drop_lines = drop_records = 0
        for offset, parsed, _ in window["lines"]:
            if offset >= cutoff:
                break
            drop_lines += 1
            drop_records += len(parsed)
        lines = window["lines"][drop_lines:]
        records = window["records"][drop_records:]
    start = max(begin, window["next"] - base) if window else begin
    offset = base + start
    for raw in data[start:end].split(b"\n")[:-1]:
        parsed = _parse_lines(raw)
        lines.append((offset, parsed, _line_state(raw, parsed)))
        records.extend(parsed)
        offset += len(raw) + 1
    return begin, end, lines, records


def _tail_window(path, st, window=None):
    """Extend or rebuild a TAIL records/state window; an unreadable tail has no records and state '?'."""
    try:
        data, reset = _window_bytes(path, st, window)
    except OSError:
        return {"inode": None, "offset": st.st_size, "data": b"", "next": st.st_size,
                "lines": [], "records": [], "state": "?"}
    base = st.st_size - len(data)
    cutoff = max(0, st.st_size - TAIL)
    begin, end, lines, records = _window_lines(data, base, cutoff, None if reset else window)
    state = (_line_state(data[max(end, cutoff - base):])
             or next((state for _, _, state in reversed(lines) if state is not None), None)
             or _line_state(data[cutoff - base:min(begin, end)]) or "?")
    return {"inode": st.st_ino, "offset": st.st_size, "data": data, "next": base + end, "lines": lines,
            "records": records, "state": state}
