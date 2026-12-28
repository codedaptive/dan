import dan.landing.approval.storage as approval_storage
from dan.landing.approval.keep_squash import keep_squash
from dan.landing.approval.settle_failed_withdraw import settle_failed_withdraw
from dan.landing.approval.withdraw_waiting import refuse_waiting
from dan.landing.documents.squash import request_squash_ref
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
    approved = None
    saved = False

    def on_saved(previous: str | None) -> None:
        nonlocal approved, saved
        approved, saved = previous, True

    def read_squash_out() -> str | None:
        squash = request_squash_ref(ports, team, zone)
        return squash[2] if squash is not None else None

    with ports.workflow.zit_lock(team.repo, "zone/orc"):
        refuse_waiting(ports, team, change_id, step)
        try:
            keep_squash(ports, team, zone, change_id, commit, reason, step=step, on_saved=on_saved)
            ports.workflow.codeteam_ccwuji(["withdraw", "orc", "--only", team.wo(wo)["workspace"]], team.repo)
        except BaseException as error:
            if saved:
                settle_failed_withdraw(
                    ports, team, zone, change_id, commit, reason, approved, error, read_squash_out, step=step
                )
            raise
        approval_storage.drop_squash_review(ports, team, zone, commit, change_id)
        return approved
