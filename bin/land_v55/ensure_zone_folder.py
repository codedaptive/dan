from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ensure_zone_folder(team: Team, zone: str, cfg: Path) -> tuple[Path, str]:
    """The zone's bookmark and folder, made at base on first use and seeded with an index when it has none (waiting up
    to seed_wait_s); returns (folder, bookmark)."""
    bookmark = f"zone/{zone}"
    folder = team.root / "zwt" / zone
    made = False
    # §4.1: one zone folder at a time. The check, the branch and the add hold the library's folder lock together;
    # that lock is not re-entrant (a second flock on the same file blocks), so the add is told not to take it again.
    with open(team.repo / ".jj" / host.codeteam_jj.LOCK_NAME, "a") as lock:
        host.fcntl.flock(lock.fileno(), host.fcntl.LOCK_EX)
        if host.git(team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{bookmark}", check=False).returncode:
            # A git branch: the colocated repository imports it as a bookmark on jj's next command.
            host.git(team.repo, "branch", bookmark, team.m.get("base", "main"))
        if not folder.exists():
            folder.parent.mkdir(parents=True, exist_ok=True)      # jj makes the workspace folder, never its parent
            host.codeteam_jj.add_zone_folder(team.repo, folder, f"zwt-{zone}", bookmark, host.zone_folder_paths(team, zone),
                                        config=cfg, lock=lambda path: host.nullcontext())
            made = True
    if made:
        # Q-58, S-11: outside the lock, which other cuts wait on (tmutil can take seconds a folder). Marks, best
        # effort, the build output that exists now; the hourly sweep marks what builds make later.
        host.codeteam_tm.exclude(host.codeteam_tm.build_dirs(folder))
    # Outside the lock too, and the caller (wo_cut_folder) holds none, so the seed may wait for its copy.
    host.seed_folder(team, folder)
    return folder, bookmark
