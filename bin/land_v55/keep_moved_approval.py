from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def keep_moved_approval(team: Team, key: str, move: codeteam_jj.ZoneMove, base: str, change_id: str | None,
                        approved: str | None, cfg: Path) -> None:
    """A moved zone's changed squash keeps its approval (at approved, read before the move) when kept_approval keeps
    it (the diff unchanged since the approved commit, S-3, or only Kong's recorded fix since the commit he reviewed,
    S-64), else goes to Kong, who is told the squash by change_id; a library failure in that check goes to Kong too, rather
    than raising and stopping the later zones' reports and the moves record. The kept approval is re-recorded through
    rerecord_if_approved (the check stays outside its lock), so an approval dropped during the move stays dropped."""
    zone = key.removeprefix("zone/")
    try:
        kept = None if approved is None else host.kept_approval(team, zone, approved, move.squash_commit, cfg)
    except host.codeteam_jj.JjError:
        kept = None
    if kept is None:
        team.notify(team.c("kong", team.m.get("guard", "Kong")), "REQUEST",
                    f"{change_id} of {key} changed in the move onto {base}; review it: show {change_id} --since-approval")
        return
    host.rerecord_if_approved(team, zone, approved, lambda: host.save_kept_approval(
        team, zone, change_id, move.squash_commit, kept, approved, moved=True))
