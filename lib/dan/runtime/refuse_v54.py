from __future__ import annotations

import sys
from contextlib import suppress
from pathlib import Path
from typing import NoReturn

from dan.failures.append_unless_logged import append_unless_logged
from dan.paths.fault_log import fault_log_path
from dan.paths.program_name import program_name

REFUSED = 5


def refuse_v54(session, manifest: Path, line: str) -> NoReturn:
    with suppress(OSError):
        append_unless_logged(session.ports.files, session.ports.clock, fault_log_path(session.home()),
                             tool=program_name("codeteam"), version="5.5", reason="v54-refused",
                             folder=str(manifest), minutes_lost=0.0)
    print(line, file=session.ports.stderr())
    sys.exit(REFUSED)
