# stage_wos: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def stage_wos(row: dict) -> list[str]:
    """The work orders a stage record holds: its wos, or, for a land recorded before D394 (no team, no wos), the names
    in its Stage 2 name "check of a, b" (D401: the next land puts a set merge back, so such a land must hold too)."""
    if "wos" in row:
        return row["wos"]
    name = row.get("name", "")
    return name.removeprefix("check of ").split(", ") if row.get("stage") == "Stage 2" and name.startswith("check of ") \
        else []
