"""published_row: the PUBLISHED_FILE row a publish appends for its landing."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def published_row(rec: dict, target: str, folder: Path, cfg: Path) -> dict:
    """The row for the landing rec published at target: {time, commit (target, where base moved), change_id, zone,
    landed (the integration commit its own land made, rec's position)}, wos (the work orders squash_wos reads: under
    ccwuji from the Wuji-Request or Request lines of the squash's source commits, under jj from the Request lines of
    its evolog; absent when not read), and rec's no_build, g6 and g8 (the ccjin proven answers for its squash and for
    the integration commit published) when it has them."""
    row = {"time": host.now(), "commit": target, "change_id": rec["change_id"], "zone": rec["zone"],
           "landed": rec["position"]}
    wos = host.squash_wos(folder, rec["commit"], cfg)
    if wos is not None:
        row["wos"] = wos
    row.update({key: rec[key] for key in ("no_build", "g6", "g8") if key in rec})
    return row
