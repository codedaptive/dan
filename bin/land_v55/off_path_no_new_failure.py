"""off_path_no_new_failure: case 1 of SPEC v5.5 §11 "A G7 failure traced to no squash": every failure G7 met fails on
the base too, so the landing adds none and publishes with no_new_failure; the failures no squash lies on go to fix
forward once, with the publish, or with the landing when no member lands again, and so do the placeless ones already
owed; landed on another tree, only what is already owed waits for the next filing ("A failure that names no place,
beside a send-back")."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def off_path_no_new_failure(team: Team, rec: dict, folder: Path, cfg: Path, step: str, backed: bool,
                            unowned: list[str]) -> None:
    """Not backed out: unowned are owed against rec and filed with every failure already owed (file_placeless: a
    failed filing is one stderr line and leaves them owed) and it publishes as it stands. Backed out: the whole batch
    lands again in the same order. When every member landed and the new tip's tree is the one G7 tested, they are
    filed the same way, G7's receipts are committed again (recommit_g7_receipts, which saves the landed record) and it
    publishes. When no member landed, they are filed the same way and nothing publishes. Landed on another tree, the
    landed record waits for a full G7 (wait_for_verdict), which meets the placed failures again; nothing is filed
    now, and what is owed waits for the next filing."""
    if not backed:
        print(f"{step}: G7's failures fail on the base too; the landing adds none and publishes as it stands")
        host.file_placeless(team, rec, unowned)
        _publish(team, rec, folder, cfg, step)
        return
    members = host.landing_members(rec)
    folder, landed = host.land_batch(team, [m["change_id"] for m in members], cfg,
                                     zones={m["change_id"]: m["zone"] for m in members})
    if landed is None:
        print(f"{step}: G7's failures fail on the base too, but no member landed again; nothing publishes")
        host.file_placeless(team, rec, unowned)
        return
    again = host.landing_members(landed)
    if [m["change_id"] for m in again] == [m["change_id"] for m in members] and _tree(team, landed) == _tree(team, rec):
        host.file_placeless(team, rec, unowned)
        host.recommit_g7_receipts(team, rec, landed, folder, cfg)
        print(f"{step}: G7's failures fail on the base too; landed again on the tree G7 tested, it publishes")
        _publish(team, landed, folder, cfg, step)
        return
    print(f"{step}: G7's failures fail on the base too; landed again on another tree, so G7 runs again")
    host.wait_for_verdict(team, None if "batch" in landed else landed["change_id"], landed, folder, cfg, step)


def _tree(team: Team, rec: dict) -> str:
    return host.out(team.repo, "rev-parse", f"{host.landing_members(rec)[-1]['position']}^{{tree}}")


def _publish(team: Team, rec: dict, folder: Path, cfg: Path, step: str) -> None:
    if "batch" in rec:
        host.publish_batch(team, rec, folder, cfg, step, no_new_failure=True)
    else:
        host.publish_landing(team, rec["change_id"], rec, folder, cfg, step, no_new_failure=True)
