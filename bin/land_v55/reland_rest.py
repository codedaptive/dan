"""reland_rest: the members left of a batch that went back land again from G6; under history "ccwuji" they wait for a
second G7 on their new tip, under jj they go through G8 or first rerun a failed check step (SPEC v5.5 §8 steps 3 and
4, §11 "What a publish runs")."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def reland_rest(team: Team, rest: list[dict], cfg: Path, recheck: list[dict] | None = None,
                step: str = "land-verdict") -> bool:
    """Land the members of rest again (land_batch: skips and conflicts as at G6); each keeps the no_build label it had
    in the batch that went back. Under history "ccwuji" the code changed, so G7 runs again in full: recheck is not
    used, nothing is published, and the landed record goes to wait_for_verdict under step (it saves the record in
    LANDING_FILE and prints G7's steps, or publishes an all-comment-only rest at once). Under jj the record is saved
    in LANDING_FILE; with no recheck, what landed is published at once, with no second G7 (publish_batch, or
    publish_landing when one landed); with recheck (the failed record's {"step", "command"} check steps), nothing is
    published: the record waits with "g7" = recheck and "g7_check_again": True, and the steps are printed for Nagatha
    to run (_print_steps). Returns whether any member landed; none landed: nothing is saved or published."""
    folder, landed = host.land_batch(team, [member["change_id"] for member in rest], cfg,
                                     zones={member["change_id"]: member["zone"] for member in rest})
    if landed is None:
        return False
    labels = {member["change_id"]: member["no_build"] for member in rest if "no_build" in member}
    for member in host.landing_members(landed):
        if member["change_id"] in labels:
            member["no_build"] = labels[member["change_id"]]
    if host.codeteam_jj.history() == "ccwuji":
        host.wait_for_verdict(team, None if "batch" in landed else landed["change_id"], landed, folder, cfg, step)
        return True
    if recheck:
        landed |= {"g7": recheck, "g7_check_again": True}
    host.save_record(team.dir / host.LANDING_FILE, landed)
    if recheck:
        _print_steps(folder, recheck)
    elif "batch" in landed:
        host.publish_batch(team, landed, folder, cfg)
    else:
        host.publish_landing(team, landed["change_id"], landed, folder, cfg)
    return True


def _print_steps(folder: Path, steps: list[dict]) -> None:
    """The check steps to run again, framed as g7_commands frames G7's steps; each command is printed verbatim, as
    recorded (it already carries its integration-group subshell)."""
    print(f"G7: run these commands in {folder}, and only these:")
    for i, step in enumerate(steps, 1):
        print(f"--- G7 step {i} of {len(steps)}: {step['step']} ---")
        print(step["command"])
        print(f"--- end of G7 step {i} ---")
