"""_read_new: the complete JSON records appended to a file since the last read, and TAIL, how much a first
read takes."""

from dan.transcripts.tail import parse_lines

# How much of a log or transcript a first read takes from the end: transcripts grow to many MB, so the deck
# limits initial reads to 64 KB, enough for its latest records.
TAIL = 65536


def _read_new(ports, state, path):
    """The complete JSON records appended to path since the last call with this state. The first call (or the
    first after the file shrank) reads the last TAIL bytes, drops the line the window cut, and records in
    state["partial"] whether it began mid-file. An unfinished last line waits for the next call. Raises OSError."""
    size = ports.files.info(path).size
    first = "offset" not in state or size < state["offset"]
    if not first and size == state["offset"]:
        return []
    if first:
        state.clear()
        start = max(0, size - TAIL)
    else:
        start = state["offset"]
    back = 1 if first and start else 0      # the byte before the window says whether its first line is whole
    data = ports.files.read_bytes(path, offset=start - back)
    base = start - back
    if back:
        newline = data.find(b"\n")
        cut = len(data) if newline < 0 else newline + 1
        data, base = data[cut:], base + cut
    end = data.rfind(b"\n") + 1
    state["offset"] = base + end
    if first:
        state["partial"] = start > 0
    return parse_lines(data[:end])
