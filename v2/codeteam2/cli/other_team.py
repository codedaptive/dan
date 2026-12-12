import tomllib
from pathlib import Path

from ..team.seat_name import seat_name
from .peers import peers
from .team_manifest import team_manifest


def other_team(team, name: str, kind: str) -> Path | None:
    """Find a peer by product address or by its explicitly named orchestrator."""
    low = name.strip().lower()
    if low == "codeteam":
        prod = "codeteam" if kind == "REQUEST" else None
    elif low.startswith("orc-"):
        prod = low[4:]
    elif low.endswith("-orc"):
        prod = low[:-4]
    else:
        return _by_orchestrator(team, low)
    if not prod or prod == str(team.product).lower():
        return None
    return team_manifest(team, prod)


def _by_orchestrator(team, low: str) -> Path | None:
    for _, manifests in peers(team):
        for path in manifests:
            try:
                m = tomllib.loads(path.read_text())
            except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
                continue
            name = seat_name(m, "orchestrator")
            if name != seat_name({}, "orchestrator") and name.lower() == low:
                return path
    return None
