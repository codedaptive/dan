from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def keep_moved_approval(team: Team, key: str, move: codeteam_jj.ZoneMove, base: str, change_id: str | None,
                        cfg: Path) -> None:
    """A moved zone's changed squash keeps its approval when kept_approval keeps it (the diff unchanged since the
    approved commit, S-3, or only Kong's recorded fix since the commit he reviewed, S-64), else goes to Kong; a jj
    failure in that check goes to Kong too, rather than raising and stopping the later zones' reports and the moves
    record. The ask to Kong is marked fresh, so the loop clears his session before delivering it, and its text is the
    whole brief: the command to show the change since his approval and the command to read his earlier findings and
    verdict on it."""
    approved = host.approved_commit(team, change_id)
    try:
        kept = None if approved is None else host.kept_approval(team, change_id, approved, move.squash_commit, cfg)
    except host.codeteam_jj.JjError:
        kept = None
    if kept is None:
        team.notify(team.c("kong", team.m.get("guard", "Kong")), "REQUEST",
                    f"{change_id} of {key} changed in the move onto {base}; review it: codeteam-land {team.manifest} "
                    f"show {change_id} --since-approval; your earlier findings and verdict on it: codeteam-land "
                    f"{team.manifest} findings {change_id}", fresh=True)
        return
    host.save_kept_approval(team, change_id, move.squash_commit, kept, approved, moved=True)
