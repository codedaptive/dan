"""tail_records: the JSON records in the last bytes of a file."""
from ._read_new import _read_new, TAIL


def tail_records(path, nbytes=TAIL):
    """The JSON records in the last nbytes of a file, first partial line dropped, bad lines skipped; [] if unreadable."""
    try:
        return _read_new({}, path, nbytes)
    except OSError:
        return []
