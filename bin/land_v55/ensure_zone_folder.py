from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ensure_zone_folder(team: Team, zone: str, cfg: Path) -> tuple[Path, str]:
    """The zone's bookmark and folder, made at base on first use; a folder that already exists is widened, best effort,
    to the zone's paths now (its deps', root_files, the conftest.py files above them and the repo-local files their
    tests load, which a folder made earlier may lack; widen_zone_folder). The manifest's [root_links] are then put beside the folder, the folder is prepared
    (the manifest's [land] prepare, when its key changed) and seeded with an index when it has none (waiting for
    the seed to finish); returns (folder, bookmark)."""
    bookmark = f"zone/{zone}"
    folder = team.root / "zwt" / zone
    made = False
    _ensure_branch(team, bookmark)
    # The walk (zone_folder_paths, which reads zone/<zone>'s commit, so after the branch) can take minutes: it runs
    # holding neither the folder lock nor the zone's ZIT lock, so other cuts and ZITs do not wait on it. A die in it
    # (the zone's paths match nothing; die already printed why), or a JjError listing the zone's files, is
    # decided under the lock below: an existing folder's widen is best effort, a new folder's add needs the paths.
    died = None
    try:
        paths = host.zone_folder_paths(team, zone)
    except (SystemExit, host.codeteam_jj.JjError) as e:
        died = e
    # §4 step 1: one zone folder at a time. The exists check and the add or the widen hold the folder lock together,
    # so two cuts never widen or add one folder at once. That lock is not re-entrant (a second flock on the same file
    # blocks): the add is told not to take it again, and widen_zone_folder takes only the zone's ZIT lock, and only
    # tries it.
    with host.codeteam_jj._exclusive(_folder_lock_path(team)):
        if not folder.exists():
            if died:
                raise died
            folder.parent.mkdir(parents=True, exist_ok=True)      # jj makes the workspace folder, never its parent
            host.codeteam_jj.add_zone_folder(team.repo, folder, f"zwt-{zone}", bookmark, paths,
                                        config=cfg, lock=lambda path: host.nullcontext())
            made = True
        elif died:
            reason = "" if isinstance(died, SystemExit) else f": {died}"
            print(f"zone folder {zone} not widened{reason}", file=host.sys.stderr)
        else:
            host.widen_zone_folder(team, zone, folder, cfg, paths=paths)
    # The links first, on a reused folder too (existing ones stay): a ZIT in the folder, or the prepare's build, may
    # read one (fulcrum's FulcrumKit/Package.swift reads ../../moot-pin).
    host.root_links(team, folder)
    # Outside the folder lock, which other cuts wait on: a first npm ci can take minutes. prepare takes its own lock.
    # Before the exclude: on a made folder the exclude marks what it brings; on a reused one the hourly sweep does.
    host.prepare(team, folder)
    if made:
        # Q-58, S-11: outside the lock, which other cuts wait on (tmutil can take seconds a folder). Marks, best
        # effort, the build output that exists now; the hourly sweep marks what builds make later.
        host.codeteam_tm.exclude(host.codeteam_tm.build_dirs(folder))
    # Outside the folder lock too, like the prepare, and the callers (wo_cut_folder, set_member_keys, and
    # existing_zone_folder for zit and squash) hold no lock, so the seed may wait for its copy.
    host.seed_folder(team, folder)
    return folder, bookmark


def _ensure_branch(team: Team, bookmark: str) -> None:
    """Make the zone's git branch at base when it is missing; the colocated repository imports it as a bookmark on jj's
    next command. The create is checked again under the folder lock, so two cuts never both make it."""
    if _branch_exists(team, bookmark):
        return
    with host.codeteam_jj._exclusive(_folder_lock_path(team)):
        if not _branch_exists(team, bookmark):
            host.git(team.repo, "branch", bookmark, team.m.get("base", "main"))


def _branch_exists(team: Team, bookmark: str) -> bool:
    return not host.git(team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{bookmark}", check=False).returncode


def _folder_lock_path(team: Team) -> Path:
    """The library's folder lock, in the history's state folder (.jj, or .git under ccwuji)."""
    jj = host.codeteam_jj
    return team.repo / jj.STATE_FOLDER[jj.history()] / jj.LOCK_NAME
