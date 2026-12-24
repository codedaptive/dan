from pathlib import Path

from dan.manifest.seats import loop_seat_name as seat_name
from dan.team.tool_senders import TOOL_SENDERS

from .peers import peer_data, peer_manifest, peers


def other_team(ports, team, name: str, kind: str) -> Path | None:
    """Find a peer by product address or by its orchestrator seat name when the name
    differs from the default or the peer sets the seat explicitly."""
    low = name.strip().lower()
    if low in TOOL_SENDERS:
        prod = "codeteam" if kind == "REQUEST" else None
    elif low.startswith("orc-"):
        prod = low[4:]
    elif low.endswith("-orc"):
        prod = low[:-4]
    else:
        return _by_orchestrator(ports, team, low)
    if not prod or prod == str(team.product).lower():
        return None
    return peer_manifest(ports, team, prod)


def _by_orchestrator(ports, team, low: str) -> Path | None:
    for _, manifests in peers(ports, team):
        for path in manifests:
            m = peer_data(ports, path)
            if m is None:
                continue
            name = seat_name(m, "orchestrator")
            if name.lower() == low and (
                name != seat_name({}, "orchestrator") or m.get("seats", {}).get("orchestrator")
            ):
                return path
    return None
