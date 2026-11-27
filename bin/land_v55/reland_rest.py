"""reland_rest: the members left of a batch that went back land again from G6 and go through G8 (SPEC v5.5 §8)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def reland_rest(team: Team, rest: list[dict], cfg: Path) -> bool:
    """Land the members of rest again (land_batch: skips and conflicts as at G6) and publish what landed at once, with
    no second G7 (_publish_rest). Returns whether any member landed; none landed: nothing is published."""
    folder, landed = host.land_batch(team, [member["change_id"] for member in rest], cfg,
                                     zones={member["change_id"]: member["zone"] for member in rest})
    if landed is None:
        return False
    _publish_rest(team, rest, landed, folder, cfg)
    return True


def _publish_rest(team: Team, rest: list[dict], landed: dict, folder: Path, cfg: Path) -> None:
    """G8 for the members landed again: each keeps the no_build label it had in the batch that went back, the record is
    saved in LANDING_FILE and published (publish_batch, or publish_landing when one landed)."""
    labels = {member["change_id"]: member["no_build"] for member in rest if "no_build" in member}
    for member in host.landing_members(landed):
        if member["change_id"] in labels:
            member["no_build"] = labels[member["change_id"]]
    host.save_record(team.dir / host.LANDING_FILE, landed)
    if "batch" in landed:
        host.publish_batch(team, landed, folder, cfg)
    else:
        host.publish_landing(team, landed["change_id"], landed, folder, cfg)
