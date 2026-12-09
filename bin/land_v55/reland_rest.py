"""reland_rest: the members left of a batch that went back land again from G6 and wait for a second G7 on their new
tip (SPEC v5.5 §8 steps 3 and 4, §11 "What a publish runs")."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def reland_rest(team: Team, rest: list[dict], cfg: Path, step: str = "land-verdict",
                placeless: list[str] | None = None) -> bool:
    """Land the members of rest again (land_batch: skips and conflicts as at G6); each keeps the no_build label it had
    in the batch that went back. The code changed, so G7 runs again in full: nothing is published, and the landed
    record goes to wait_for_verdict under step (it saves the record in LANDING_FILE and prints G7's steps, or
    publishes an all-comment-only rest at once). A non-empty placeless (fresh failures that name no place, owed to
    orc; rec's carried ones are owed by the reset, not passed) goes into the landed record as "g7_placeless", filed when
    it publishes (off_path_fix_forward). Returns whether any
    member landed; none landed: nothing is saved or published, and placeless is left to the caller to file."""
    folder, landed = host.land_batch(team, [member["change_id"] for member in rest], cfg,
                                     zones={member["change_id"]: member["zone"] for member in rest})
    if landed is None:
        return False
    labels = {member["change_id"]: member["no_build"] for member in rest if "no_build" in member}
    for member in host.landing_members(landed):
        if member["change_id"] in labels:
            member["no_build"] = labels[member["change_id"]]
    if placeless:
        landed["g7_placeless"] = list(placeless)
    host.wait_for_verdict(team, None if "batch" in landed else landed["change_id"], landed, folder, cfg, step)
    return True
