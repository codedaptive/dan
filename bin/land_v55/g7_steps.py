from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def g7_steps(team: Team, folder: Path, rec: dict) -> None:
    """Work out the waiting landing's G7 steps in `folder` (g7_commands from rec["base"]) and keep them in rec under
    "g7". G7 runs over rec["changed"] less the files that only members labelled no_build (comment-only) changed, so
    a file a built member also changed stays. When G7 runs ccjin, rec["g7_no_checks"] gets the reached zones with no
    integration check (g7_commands' no_checks, [] when every zone has one): its presence tells land-verdict to commit
    G7's receipts. Only rec changes; the caller saves it."""
    members = host.landing_members(rec)
    tested = {path for member in members if "no_build" not in member for path in member["changed"]}
    comment_only = {path for member in members if "no_build" in member for path in member["changed"]} - tested
    steps = host.g7_commands(team, folder, rec["base"], [path for path in rec["changed"] if path not in comment_only])
    rec["g7"] = steps
    if (no_checks := getattr(steps, "no_checks", None)) is not None:
        rec["g7_no_checks"] = no_checks
