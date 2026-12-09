"""reland_rest: the members left of a batch that went back land again from G6 and wait for a second G7 on their new
tip (SPEC v5.5 §8 steps 3 and 4, §11 "What a publish runs")."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def reland_rest(team: Team, rest: list[dict], cfg: Path, step: str = "land-verdict") -> bool:
    """Land the members of rest again (land_batch: skips and conflicts as at G6); each keeps the no_build label it had
    in the batch that went back. The code changed, so G7 runs again in full: nothing is published, and the landed
    record goes to wait_for_verdict under step (it saves the record in LANDING_FILE and prints G7's steps, or
    publishes an all-comment-only rest at once). The G7 failures owed in OWED_FILE stay there; the landed record's
    publish files them. Returns whether any member landed; none landed: nothing is saved or published, and filing what
    is owed is left to the caller."""
    folder, landed = host.land_batch(team, [member["change_id"] for member in rest], cfg,
                                     zones={member["change_id"]: member["zone"] for member in rest})
    if landed is None:
        return False
    labels = {member["change_id"]: member["no_build"] for member in rest if "no_build" in member}
    for member in host.landing_members(landed):
        if member["change_id"] in labels:
            member["no_build"] = labels[member["change_id"]]
    host.wait_for_verdict(team, None if "batch" in landed else landed["change_id"], landed, folder, cfg, step)
    return True
