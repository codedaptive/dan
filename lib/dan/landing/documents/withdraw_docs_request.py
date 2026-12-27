import dan.landing.approval.storage as approval_storage
from dan.landing.approval.keep_squash import keep_squash
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def withdraw_docs_request(
    ports: LandingPorts,
    team: Team,
    wo: str,
    change_id: str,
    commit: str,
    reason: str,
    *,
    step: str,
) -> str | None:
    zone = f"docs:{wo}"
    with ports.workflow.zit_lock(team.repo, "zone/orc"):
        approved = keep_squash(ports, team, zone, change_id, commit, reason, step=step)
        ports.workflow.codeteam_ccwuji(["withdraw", "orc", "--only", team.wo(wo)["workspace"]], team.repo)
        approval_storage.drop_squash_review(ports, team, zone, commit, change_id)
        return approved
