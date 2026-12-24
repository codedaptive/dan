"""What an index's writer.pid says."""
import errno
import json
from pathlib import Path

UNREADABLE = (None, None)


def check_writer_record(index, ports):
    """The recorded pid and root folder, UNREADABLE for a record that cannot be trusted, None with no record."""
    try:
        record = json.loads(ports.files.read_text(index / "writer.pid"))
        pid, root = record["pid"], Path(record["root"])
    except OSError as error:
        return None if error.errno == errno.ENOENT else UNREADABLE
    except (ValueError, TypeError, KeyError):
        return UNREADABLE
    return (pid, root) if type(pid) is int else UNREADABLE
