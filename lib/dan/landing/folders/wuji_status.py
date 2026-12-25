from pathlib import Path

from dan.model.errors import WujiRefused
from dan.ports.landing import LandingPorts

_TRIES = 6
_PAUSE_SECONDS = 2
_NO_FOLDER = "no folder at "


def wuji_status(ports: LandingPorts, tree: Path | str) -> dict:
    """Return ccwuji status, retrying while it meets a sibling worktree that has just vanished."""
    for _ in range(_TRIES - 1):
        try:
            return ports.history.codeteam_ccwuji(["status"], tree, actor=None)
        except WujiRefused as error:
            if not _sibling_vanished(ports, tree, error.answer):
                raise
        ports.clock.sleep(_PAUSE_SECONDS)
    return ports.history.codeteam_ccwuji(["status"], tree, actor=None)


def _sibling_vanished(ports: LandingPorts, tree: Path | str, answer: dict) -> bool:
    own = ports.files.resolve(tree)
    return any(
        ports.files.resolve(line.partition(_NO_FOLDER)[2].strip()) != own
        for line in answer.get("lines", ())
        if _NO_FOLDER in line
    )
