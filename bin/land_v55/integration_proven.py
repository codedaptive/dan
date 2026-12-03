from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def integration_proven(team: Team, rec: dict, folder: Path) -> None:
    """G8 (SPEC-tatertot-stage5 §2 G8, §5.4): on a team that runs ccjin, set rec["g8"], unless rec already has one, to
    ccjin_proven's answer for the commit integration is at now, read from its branch before G8's second read of the
    review and the publish move base there (a G7 receipts commit made after the landing sits on it, so the record's
    position is not that commit). Any other team: rec is left as it is and ccjin is not called."""
    if "g8" in rec or not host.runs_ccjin(team):
        return
    rec["g8"] = host.ccjin_proven(team, host.out(team.repo, "rev-parse", f"refs/heads/{team.integration}"), folder)
