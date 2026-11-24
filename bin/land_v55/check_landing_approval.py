from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def check_landing_approval(team: Team, change: str, change_id: str, zone: str, current: str, cfg: Path) -> None:
    """The zone's squash out needs an approval at its current commit (approval_record, with current for an old-form
    record). An approval recorded with a fix (approve --with-fix) is held with exit 3, nothing written, while the
    squash is unchanged since the reviewed commit: the fix is not folded in yet. An approval at an earlier commit is
    re-recorded when kept_approval keeps it (the diff unchanged since, settled S-3, or only Kong's recorded fix since
    the commit he reviewed), and refused with exit 3 otherwise. change and change_id only name the squash in the
    printed lines."""
    record = host.approval_record(team, zone, current)
    if record is None:
        host.die(f"land-change {change}: no approval recorded")
    approved, reviewed, fix = record.get("commit_id"), record.get("reviewed"), record.get("fix")
    if (isinstance(reviewed, str) and isinstance(fix, str) and fix
            and host.codeteam_jj.unchanged_since(team.repo, current, reviewed, config=cfg)):
        host.die(f"land-change {change}: held: the fix approved with it at {reviewed} is not folded in yet; fold it "
                 f"into {change_id}, then land it again", host.GATE)
    if approved == current:
        return
    kept = host.kept_approval(team, zone, approved, current, cfg)
    if kept is None:
        host.die(f"land-change {change}: changed since its approval at {approved}; Kong reviews it again", host.GATE)
    host.save_kept_approval(team, zone, change_id, current, kept, approved)
