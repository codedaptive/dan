from contextlib import suppress
from pathlib import Path
from typing import NoReturn

from dan.failures.append_unless_logged import append_unless_logged
from dan.failures.v54_refused import V54Refused
from dan.model.dan_version import dan_version


def refuse_v54(files, clock, log: str | Path, tool: str, manifest: Path, line: str) -> NoReturn:
    with suppress(OSError):
        append_unless_logged(files, clock, log, tool=tool, version=dan_version(), reason="v54-refused",
                             folder=str(manifest), minutes_lost=0.0)
    raise V54Refused(line)
