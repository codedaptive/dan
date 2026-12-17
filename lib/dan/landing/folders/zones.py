from __future__ import annotations

import sys
from dan.landing.folders.ting_index import index_folder_later
from collections.abc import Callable
from contextlib import ExitStack, nullcontext
from pathlib import Path

from dan.landing.folders.guards import jj_failures
from dan.landing.folders.index import seed_folder
from dan.landing.folders.paths import zone_folder_paths
from dan.landing.landing.workspace import prepare
from dan.landing.shared.commands import die, git
from dan.landing.wo_trees.links import root_links
from dan.model.errors import JjError
from dan.model.history import LOCK_NAME, STATE_FOLDER
from dan.model.wuji import lock_held
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def folder_lock_path(ports: LandingPorts, team: Team) -> Path:
    """The library's folder lock, in the repository's .git; when the repository is itself a worktree (its .git is a
    file), in the common git folder git names for it; when git names none, at <repo>/.git/<lock> as for a
    repository, which fails there since .git is a file."""
    state = team.repo / STATE_FOLDER["ccwuji"]
    if is_file(state, ports=ports):
        # A worktree's .git is a file, so a lock under it fails with NotADirectoryError.
        common = git(ports, team.repo, "rev-parse", "--path-format=absolute", "--git-common-dir",
                          check=False).stdout.strip()
        if common:
            return Path(common) / LOCK_NAME
    return state / LOCK_NAME


# A held-lock refusal runs nothing, so a retry costs one ccwuji start; ccwuji holds each of its locks (the folders lock
# for its folder ops, the op-log lock for an op, a join lock for a join) for seconds, so 2 s takes a lock soon after
# it frees without starting ccwuji many times a second.
_POLL_SECONDS = 2


def ccwuji_folder_retry(ports: LandingPorts, attempt: Callable[[], object], what: str) -> object:
    """attempt's value, calling it again every _POLL_SECONDS while it raises a ccwuji refusal naming any held Wuji lock
    (a line with ".lock is held by", shared's codeteam_jj._lock_held): such a refusal ran nothing, so it is tried
    again (SPEC v5.5 §11 "A held Wuji lock"). ccwuji refuses a held folders lock at once (outcome "busy", exit 4) and a
    held op-log lock after its own ~10 s wait (outcome "failed", exit 5, or "busy", exit 4, as ccwuji 0.9.3 and 0.9.4
    have answered); the outcome does not matter, only the line, which also names the holder. Any other refusal is
    raised at once: exit 4 "ref moved", which names no lock, or a failed answer with no held-lock line. So a caller
    that passed wait False still waits out a held lock with its own locks released. No deadline: the wait fails
    nothing (SPEC-time-limits §3.2), and ccwuji frees the lock when its op ends. The first such refusal prints one
    line to stderr naming `what` and ccwuji's answer lines; any other exception propagates at once."""
    told = False
    while True:
        try:
            return attempt()
        except JjError as e:
            # answer is None when ccwuji's answer was not JSON, and _lock_held reads it as a dict.
            if not isinstance(e.answer, dict) or not lock_held(e.answer):
                raise
            if not told:
                print(f"{what}: waiting for ccwuji's lock: {'; '.join(e.answer['lines'])}", file=sys.stderr)
                told = True
        ports.clock.sleep(_POLL_SECONDS)


def ensure_zone_folder(ports: LandingPorts, team: Team, zone: str, *, wait: bool = False) -> tuple[Path, str]:
    """The zone's bookmark and folder, made at base on first use; a folder that already exists is widened, best effort,
    to the zone's paths now (its deps', root_files, and the conftest.py files above them, which a folder made earlier
    may lack; widen_zone_folder). The manifest's [root_links] are then put beside the folder, the folder is prepared
    (the manifest's [land] prepare, when its key changed) and seeded without waiting for Ting init;
    returns (folder, bookmark).
    The add and the widen pass ccwuji wait=False, so ccwuji refuses them at once while its folders lock is held, and
    after its own ~10 s wait while its op-log lock is. wait=True (wo_cut_folder, and existing_zone_folder for zit):
    on that refusal, wait with no deadline (ccwuji_folder_retry) instead of failing the add or printing `not
    widened`; each try takes the folder lock and releases it before the wait, so other cuts and ZITs wait behind one
    try, not the whole wait.
    wait=False: a busy add raises and a busy widen prints `zone folder <zone> not widened: <e>`, like any other JjError."""
    bookmark = ports.ensure_zone_branch(team, zone)
    folder = team.root / "zwt" / zone
    # The walk (zone_folder_paths, which reads zone/<zone>'s commit, so after the branch) can take minutes: it runs
    # holding neither the folder lock nor the zone's ZIT lock, so other cuts and ZITs do not wait on it. A die in it
    # (the zone's paths are not in its commit; die already printed why), or a JjError listing the zone's files, is
    # decided under the lock below: an existing folder's widen is best effort, a new folder's add needs the paths.
    died = None
    try:
        paths = zone_folder_paths(ports, team, zone)
    except (SystemExit, JjError) as e:
        died = e
    widening = False

    def attempt() -> bool:
        # §4 step 1: one zone folder at a time. The exists check and the add or the widen hold the folder lock
        # together, so two cuts never widen or add one folder at once. That lock is not re-entrant (a second flock on
        # the same file blocks): the add is told not to take it again, and widen_zone_folder takes only the zone's ZIT
        # lock, and only tries it. Under wait, both are released before each wait and the check is made again after
        # it: another cut may have made the folder meanwhile.
        nonlocal widening
        with ports.history.exclusive(folder_lock_path(ports, team)):
            if not ports.files.exists(folder):
                if died:
                    raise died
                ports.files.ensure_folder(folder.parent)  # add_zone_folder makes the folder, never its parent
                ports.history.add_zone_folder(team.repo, folder, f"zwt-{zone}", bookmark, paths,
                                              lock=lambda path: nullcontext(), wait=False)
                return True
            if died:
                reason = "" if isinstance(died, SystemExit) else f": {died}"
                print(f"zone folder {zone} not widened{reason}", file=sys.stderr)
                return False
            widening = True
            widen_zone_folder(ports, team, zone, folder, paths=paths, raise_errors=wait)
            return False

    try:
        made = ccwuji_folder_retry(ports, attempt, f"zone folder {zone}") if wait else attempt()
    except JjError as e:
        # Only under wait does a widen's JjError reach here: it is not the busy lock, so best effort as without wait.
        if not widening:
            raise
        print(f"zone folder {zone} not widened: {e}", file=sys.stderr)
        made = False
    # The links first, on a reused folder too (existing ones stay): a ZIT in the folder, or the prepare's build, may
    # read one (fulcrum's FulcrumKit/Package.swift reads ../../moot-pin).
    root_links(ports, team, folder)
    # Outside the folder lock, which other cuts wait on: a first npm ci can take minutes. prepare takes its own lock.
    # Before the exclude: on a made folder the exclude marks what it brings; on a reused one the hourly sweep does.
    prepare(ports, team, folder)
    if made:
        # Q-58, S-11: outside the lock, which other cuts wait on (tmutil can take seconds a folder). Marks, best
        # effort, the build output that exists now; the hourly sweep marks what builds make later.
        ports.exclude(ports.build_dirs(folder))
    seed_folder(ports, team, folder, wait=False)
    index_folder_later(ports, folder)
    return folder, bookmark


def widen_zone_folder(ports: LandingPorts, team: Team, zone: str, folder: Path, *, held: bool = False,
                      paths: list[str] | None = None, raise_errors: bool = False, wait: bool = False) -> bool | None:
    """Widen the zone's folder to its zone folder paths at zone/<zone>'s commit, best effort: a widen only adds paths
    the folder worked without until now, so a JjError prints `zone folder <zone> not widened: <e>`, a die in
    zone_folder_paths (the zone's paths are not in its commit; die already printed why) prints `zone folder <zone> not
    widened`, and the caller goes on; the next use or zit retries. Returns True when the widen ran, None when it was
    skipped because the zone's ZIT lock is held, False when it failed, so a caller that needs the folder current can
    keep the zone for a retry.
    raise_errors=True: a JjError propagates instead of printing, after the ZIT lock is released, so ensure_zone_folder's
    wait can tell ccwuji's busy folders or op-log lock from other errors (ccwuji_folder_retry) and print the line
    itself.
    held=False: the zone's ZIT lock is only tried, never waited on, so there is no lock-order deadlock with zit, which
    holds the ZIT lock and never the folder lock, and a running ZIT never sees files appear mid-run. When zit, a join,
    a squash or a move holds it the widen is skipped silently (None); zit widens when it starts. A JjError taking the
    lock is best effort too (raised under raise_errors). held=True: the caller already holds the ZIT lock, whose flock
    is not re-entrant (a second flock on the same file blocks), so none is taken.
    paths: the zone folder paths the caller already walked (ensure_zone_folder, outside both locks); the folder is
    widened to them as given and zone_folder_paths is not called, so the ZIT lock covers only the widen. None: they are
    walked here, under the ZIT lock.
    Each widen_folder call passes wait=False, so ccwuji refuses it at once while its folders lock is held, and after
    its own ~10 s wait while its op-log lock is.
    wait=False: that refusal is a JjError like any other, printed as `zone folder <zone> not widened: <e>` (or raised
    under raise_errors). wait=True: on that refusal retry with no deadline (ccwuji_folder_retry, one line naming the
    lock); each try takes the ZIT lock as held says and releases it before the wait. Any other JjError is best effort
    as above, even under raise_errors."""
    if wait:
        try:
            return ccwuji_folder_retry(ports, lambda: widen_zone_folder(ports, team, zone, folder, held=held, paths=paths,
                                                                           raise_errors=True), f"zone folder {zone}")
        except JjError as e:
            print(f"zone folder {zone} not widened: {e}", file=sys.stderr)
        return False
    with ExitStack() as stack:
        try:
            if not held:
                stack.enter_context(ports.history.zit_lock(team.repo, f"zone/{zone}", lock=ports.try_exclusive))
            ports.history.widen_folder(folder, zone_folder_paths(ports, team, zone) if paths is None else paths,
                                       wait=False)
        except BlockingIOError:
            return None
        except JjError as e:
            if raise_errors:
                raise
            print(f"zone folder {zone} not widened: {e}", file=sys.stderr)
            return False
        except SystemExit:
            print(f"zone folder {zone} not widened", file=sys.stderr)
            return False
    return True


def existing_zone_folder(ports: LandingPorts, team: Team, command: str, zone: str) -> Path:
    """The zone's folder, <team.root>/zwt/<zone>. A missing one is made as a request cut makes it (see
    ensure_zone_folder), a library failure there exiting 1 as `<command> <zone>: <error>`; callers call this before taking
    any lock, so ensure's folder lock cannot deadlock. For every command the first-use add (and the widen) waits while
    ccwuji's folders or op-log lock is held (ensure_zone_folder wait=True, SPEC v5.5 §4 step 1), as a cut does.
    squash-withdraw instead dies (exit 5) on a missing folder: no
    code removes a zone folder, so a zone without one has never squashed and has no squash out to withdraw; making
    one would run the prepare and seed for nothing."""
    folder = team.root / "zwt" / zone
    if ports.files.is_dir(folder):
        return folder
    if command == "squash-withdraw":
        die(ports, f"{command} {zone}: no zone folder at {folder}")
    with jj_failures(ports, f"{command} {zone}"):
        return ensure_zone_folder(ports, team, zone, wait=True)[0]
