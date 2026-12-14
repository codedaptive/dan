"""A transcript's JSON records, read whole for the moot guard's checks."""
from dan.transcripts.tail import parse_lines


def _records(files, transcript):
    """The transcript's records (JSON objects) in file order; a line that does not parse is skipped, and a missing
    or unreadable file has none."""
    try:
        return parse_lines(files.read_text(transcript, errors="ignore"))
    except OSError:
        return []
