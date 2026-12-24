from __future__ import annotations

from pathlib import Path

from dan.model.errors import JjError
from dan.ports.landing import LandingPorts


def wuji_partners(ports: LandingPorts, tree: str | None) -> list[dict]:
    if not tree or not ports.files.is_dir(Path(tree)):
        return []
    try:
        answer = ports.history.codeteam_ccwuji(["status"], tree, actor=None)
    except JjError:
        return []
    return list(answer.get("partners", ()))
