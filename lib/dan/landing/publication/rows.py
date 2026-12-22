from __future__ import annotations

from pathlib import Path

import dan.landing.publication.followups as publication_followups
from dan.landing.shared.commands import now
from dan.ports.landing import LandingPorts


def published_row(ports: LandingPorts, rec: dict, target: str, folder: Path) -> dict:
    """The row for the landing rec published at target: {time, commit (target, where base moved), change_id, zone,
    landed (the integration commit its own land made, rec's position)}, wos (the work orders squash_wos reads from
    the Wuji-Request or Request lines of the squash's source commits; absent when not read), and any no_build,
    result_ids, or g7_result evidence."""
    row = {
        "time": now(ports),
        "commit": target,
        "change_id": rec["change_id"],
        "zone": rec["zone"],
        "landed": rec["position"],
    }
    wos = publication_followups.squash_wos(ports, folder, rec["commit"])
    if wos is not None:
        row["wos"] = wos
    evidence = ("no_build", "result_ids", "g7_result")
    row.update({key: rec[key] for key in evidence if key in rec})
    return row
