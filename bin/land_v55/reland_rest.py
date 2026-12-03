"""reland_rest: the members left of a batch that went back land again from G6 and go through G8, or, when a failed
check step is to run again, wait for it before G8 (SPEC v5.5 §8 step 3)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def reland_rest(team: Team, rest: list[dict], cfg: Path, recheck: list[dict] | None = None) -> bool:
    """Land the members of rest again (land_batch: skips and conflicts as at G6); each keeps the no_build label it had
    in the batch that went back, and the record is saved in LANDING_FILE. With no recheck, what landed is published at
    once, with no second G7 (publish_batch, or publish_landing when one landed). With recheck (the failed record's
    {"step", "command"} check steps), nothing is published: the record waits with "g7" = recheck and
    "g7_check_again": True, and the steps are printed for Nagatha to run (_print_steps). Returns whether any member
    landed; none landed: nothing is saved or published."""
    folder, landed = host.land_batch(team, [member["change_id"] for member in rest], cfg,
                                     zones={member["change_id"]: member["zone"] for member in rest})
    if landed is None:
        return False
    labels = {member["change_id"]: member["no_build"] for member in rest if "no_build" in member}
    for member in host.landing_members(landed):
        if member["change_id"] in labels:
            member["no_build"] = labels[member["change_id"]]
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
