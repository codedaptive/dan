from dan.ports.team import LandingTeam as Team


def tell_withdrawn(
    team: Team, zone: str, change_id: str, commit: str, reason: str, approved: str | None
) -> None:
    """The NOTEs a withdraw sends (SPEC v5.5 §7 step 6): Kong with the change ID, zone, commit and reason, and Nagatha
    too when the squash was approved (approved names the approved commit)."""
    team.notify(
        team.c("kong", team.m.get("guard", "Kong")),
        "NOTE",
        f"{change_id} (zone {zone}) withdrawn at {commit}: {reason}. Its review is closed; the "
        "zone's next squash is a new change",
    )
    if approved is not None:
        team.notify(
            team.c("nagatha", "Nagatha"),
            "NOTE",
            f"{change_id} (zone {zone}) withdrawn: {reason}. It was approved at {approved}; it is not landed",
        )
