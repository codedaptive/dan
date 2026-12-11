from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ensure_zone_folder(team: Team, zone: str, *, wait: bool = False, held: bool = False) -> tuple[Path, str]:
    """The zone's bookmark and folder, made at base on first use; a folder that already exists is widened, best effort,
    to the zone's paths now (its deps', root_files, and the conftest.py files above them, which a folder made earlier
    may lack; widen_zone_folder). The manifest's [root_links] are then put beside the folder, the folder is prepared
    (the manifest's [land] prepare, when its key changed) and seeded with an index when it has none (waiting for
    the seed to finish); returns (folder, bookmark).
    wait=True (wo_cut_folder, and existing_zone_folder for zit): while ccwuji refuses the add or the widen because its
    folders or op-log lock is held, wait for it with no deadline (ccwuji_folder_retry) instead of failing the add or
    printing `not widened`; each try takes the folder lock and releases it before the wait, so folder ops on other
    zones wait behind one try, not the whole wait.
    wait=False: a busy add raises and a busy widen prints `zone folder <zone> not widened: <e>`, like any other JjError.
    held=True (wo_cut_folder): the caller holds the zone's ZIT lock, so the widen does not take it again (its flock is
    not re-entrant). Nothing here waits on the ZIT lock (the widen only tries it when not held), so the one order is
    the ZIT lock, then the folder lock."""
    bookmark = f"zone/{zone}"
    folder = team.root / "zwt" / zone
    _ensure_branch(team, zone, bookmark)
    # The walk (zone_folder_paths, which reads zone/<zone>'s commit, so after the branch) can take minutes: it runs
    # holding neither the folder lock nor the zone's ZIT lock, so other cuts and ZITs do not wait on it. A die in it
    # (the zone's paths are not in its commit; die already printed why), or a JjError listing the zone's files, is
    # decided under the lock below: an existing folder's widen is best effort, a new folder's add needs the paths.
    died = None
    try:
        paths = host.zone_folder_paths(team, zone)
    except (SystemExit, host.codeteam_jj.JjError) as e:
        died = e
    widening = False

    def attempt() -> bool:
        # §4 step 1: one zone folder at a time. The exists check and the add or the widen hold the folder lock
        # together, so two cuts never widen or add one folder at once. That lock is not re-entrant (a second flock on
        # the same file blocks): the add is told not to take it again, and widen_zone_folder only tries the zone's ZIT
        # lock, or takes none when held says the caller has it. Under wait, the folder lock and any ZIT lock the widen
        # took are released before each wait and the check is made again after it: another cut may have made the
        # folder meanwhile.
        nonlocal widening
        with host.codeteam_jj._exclusive(host.folder_lock_path(team)):
            if not folder.exists():
                if died:
                    raise died
                folder.parent.mkdir(parents=True, exist_ok=True)  # add_zone_folder makes the folder, never its parent
                host.codeteam_jj.add_zone_folder(team.repo, folder, f"zwt-{zone}", bookmark, paths,
                                                 lock=lambda path: host.nullcontext())
                return True
            if died:
                reason = "" if isinstance(died, SystemExit) else f": {died}"
                print(f"zone folder {zone} not widened{reason}", file=host.sys.stderr)
                return False
            widening = True
            host.widen_zone_folder(team, zone, folder, paths=paths, raise_errors=wait, held=held)
            return False

    try:
        made = host.ccwuji_folder_retry(attempt, f"zone folder {zone}") if wait else attempt()
    except host.codeteam_jj.JjError as e:
        # Only under wait does a widen's JjError reach here: it is not the busy lock, so best effort as without wait.
        if not widening:
            raise
        print(f"zone folder {zone} not widened: {e}", file=host.sys.stderr)
        made = False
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
    # Outside the folder lock too, like the prepare, and the callers (wo_cut_folder, and existing_zone_folder for zit
    # and squash) hold no folder lock, so the seed may wait for its copy.
    host.seed_folder(team, folder)
    return folder, bookmark


def _ensure_branch(team: Team, zone: str, bookmark: str) -> None:
    """Make the zone's git branch at base when it is missing. The create is checked again under the folder lock, so
    two cuts never both make it."""
    if host.zone_branch_exists(team, zone):
        return
    with host.codeteam_jj._exclusive(host.folder_lock_path(team)):
        if not host.zone_branch_exists(team, zone):
            host.git(team.repo, "branch", bookmark, team.m.get("base", "main"))
