import dan.landing.landing.membership as landing_membership
from dan.landing.landing.member_changes import member_changes
from dan.landing.shared.commands import die, git, now
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam

_G7_EVIDENCE = {
    "g7_failed", "g7_failures", "g7_result", "g7_tested", "g7_jin_failed", "result_ids", "g7_check_again",
}


def still_landed(ports: LandingPorts, team: LandingTeam, rec: dict) -> dict | None:
    """Return the members still on integration as a waiting record, or None if none remain."""
    integration = f"refs/heads/{team.integration}"
    members = landing_membership.landing_members(rec)
    kept = []
    for member in members:
        if not member.get("position"):
            continue
        result = git(ports, team.repo, "merge-base", "--is-ancestor", member["position"], integration, check=False)
        if result.returncode == 0:
            kept.append(member)
        elif result.returncode != 1:
            die(ports, result.stderr.strip())
    if not kept:
        return None
    if len(kept) == len(members):
        return rec
    return {
        **{key: value for key, value in rec.items() if key not in _G7_EVIDENCE},
        "batch": kept,
        "position": kept[-1]["position"],
        "changed": member_changes(kept),
        "added": now(ports),
    }
