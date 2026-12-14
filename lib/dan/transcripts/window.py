"""Incremental deck transcript windows, using absolute byte offsets."""
from .state import record_state
from .tail import decoded, parse_lines, tail_lines


def _line_state(raw, records=()):
    """The newest scheduler verdict among decoded splitlines pieces, including unfinished or cut lines."""
    pieces = tail_lines(raw)
    # A normal UTF-8 object has already been parsed for the records window. BOMs and UTF-16/32 byte JSON do not
    # have the same meaning to json.loads after UTF-8 decoding; Unicode separators can split an object apart.
    if len(pieces) == 1 and records and pieces[0].lstrip().startswith("{") and "\x00" not in pieces[0]:
        return record_state(records[0])
    for rec in decoded(reversed(pieces)):
        if isinstance(rec, dict):
            state = record_state(rec)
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
        parsed = parse_lines(raw)
        lines.append((offset, parsed, _line_state(raw, parsed)))
        records.extend(parsed)
        offset += len(raw) + 1
    return begin, end, lines, records


def parse_window(data, inode, size, limit, window=None):
    """Keep complete records and the freshest verdict, including any partial edge lines."""
    base = size - len(data)
    cutoff = max(0, size - limit)
    begin, end, lines, records = _window_lines(data, base, cutoff, window)
    state = (_line_state(data[max(end, cutoff - base):])
             or next((state for _, _, state in reversed(lines) if state is not None), None)
             or _line_state(data[cutoff - base:min(begin, end)]) or "?")
    return {"inode": inode, "offset": size, "data": data, "next": base + end, "lines": lines,
            "records": records, "state": state}
