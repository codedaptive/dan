"""Recognize a cached zone-test answer at the start of a job log."""
import re
from pathlib import Path

from dan.model.queue import SINGLE_WAIT
from dan.ports.files import Files

ANSWERED = re.compile(r"zone-test: (PASS|FAIL|TIMEOUT) at \d\d:\d\d already recorded")
LINE_BYTES = 512


def log_answered(files: Files, path: Path, *, crlf: bool) -> bool:
    """Only leading wait lines may precede the answer. The runner also accepts CRLF
    waits, while the in-place fallback checks the exact LF lines it writes."""
    offset = 0
    try:
        while True:
            chunk = files.read_bytes(path, offset=offset, limit=LINE_BYTES)
            line, sep, _ = chunk.partition(b"\n")
            wait = line.rstrip(b"\r") if crlf else line
            if not sep or wait != SINGLE_WAIT.encode():
                return ANSWERED.match(line.decode(errors="replace")) is not None
            offset += len(line) + 1
    except OSError:
        return False
