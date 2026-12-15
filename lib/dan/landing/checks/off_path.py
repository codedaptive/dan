from __future__ import annotations

from pathlib import Path

import dan.landing.checks.commits as checks_commits
import dan.landing.checks.owed as checks_owed
import dan.landing.landing.assemble as landing_assemble
import dan.landing.landing.membership as landing_membership
import dan.landing.landing.waiting as landing_waiting
import dan.landing.publication.batch as publication_batch
import dan.landing.publication.single as publication_single
from dan.landing.checks.receipts import work_changes
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def off_path_no_new_failure(
    ports: LandingPorts, team: Team, rec: dict, folder: Path, step: str, backed: bool, unowned: list[str]
) -> None:
    """Not backed out: unowned are owed against rec and filed with every failure already owed (file_placeless: a
    failed filing is one stderr line and leaves them owed) and it publishes as it stands. Backed out: the whole batch
    lands again in the same order. When every member landed and the new tip matches the tested tree outside
    the receipt directories, they are filed the same way. G7's receipts are committed again
    (recommit_g7_receipts, which saves the landed record) and it publishes. When no member landed, they are
    filed the same way and nothing publishes. On another tree, the landed record waits for a full G7
    (wait_for_verdict), which meets the placed failures again. What is owed waits for the next filing."""
    if not backed:
        ports.emit(f"{step}: G7's failures fail on the base too; the landing adds none and publishes as it stands")
        checks_owed.file_placeless(ports, team, rec, unowned)
        _publish(ports, team, rec, folder, step)
        return
    members = landing_membership.landing_members(rec)
    folder, landed = landing_assemble.land_batch(
        ports, team, [m["change_id"] for m in members], zones={m["change_id"]: m["zone"] for m in members}
    )
    if landed is None:
        ports.emit(f"{step}: G7's failures fail on the base too, but no member landed again; nothing publishes")
        checks_owed.file_placeless(ports, team, rec, unowned)
        return
    if _same_landing(ports, team, members, landing_membership.landing_members(landed)):
        checks_owed.file_placeless(ports, team, rec, unowned)
        checks_commits.recommit_g7_receipts(ports, team, rec, landed, folder)
        ports.emit(f"{step}: G7's failures fail on the base too; landed again on the tree G7 tested, it publishes")
        _publish(ports, team, landed, folder, step)
        return
    ports.emit(f"{step}: G7's failures fail on the base too; landed again on another tree, so G7 runs again")
    landing_waiting.wait_for_verdict(
        ports, team, None if "batch" in landed else landed["change_id"], landed, folder, step
    )


def _same_landing(ports: LandingPorts, team: Team, members: list[dict], again: list[dict]) -> bool:
    """Reusing a G7 verdict requires the same members in order and identical work on the two tips."""
    return [m["change_id"] for m in again] == [m["change_id"] for m in members] and not work_changes(
        ports, team.repo, members[-1]["position"], again[-1]["position"]
    )


def _publish(ports: LandingPorts, team: Team, rec: dict, folder: Path, step: str) -> None:
    if "batch" in rec:
        publication_batch.publish_batch(ports, team, rec, folder, step, no_new_failure=True)
    else:
        publication_single.publish_landing(ports, team, rec["change_id"], rec, folder, step, no_new_failure=True)
