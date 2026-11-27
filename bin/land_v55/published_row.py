"""published_row: the PUBLISHED_FILE row a publish appends for its landing."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def published_row(rec: dict, target: str, folder: Path, cfg: Path) -> dict:
    """The row for the landing rec published at target: {time, commit (target, where base moved), change_id, zone,
    landed (the integration commit its own land made, rec's position)}, wos (the work orders the squash's commits name
    in their Request lines, squash_wos; absent when they could not be read or under history mr), and rec's no_build
    when it has one."""
    row = {"time": host.now(), "commit": target, "change_id": rec["change_id"], "zone": rec["zone"],
           "landed": rec["position"]}
    wos = host.squash_wos(folder, rec["commit"], cfg)
    if wos is not None:
        row["wos"] = wos
    if "no_build" in rec:
        row["no_build"] = rec["no_build"]
    return row
