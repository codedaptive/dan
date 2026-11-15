from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def filtered_findings(items: list[dict], a) -> list[dict]:
    """items with only the open ones under --open and only the zone's under --zone."""
    return [x for x in items if (not a.open or x["state"] == "open") and (not a.zone or x["zone"] == a.zone)]
