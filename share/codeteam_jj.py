"""jj steps for branch flow v5.5: the team's repository, its zone and request folders, joins, squashes and their review,
reworks, landing on integration, publishing the base and the moves of every zone after a publish.

jj calls made through `_jj` run with JJ_CONFIG and XDG_CONFIG_HOME inside the team's folder, so none of them reaches
$HOME/.config/jj (git calls are not covered, nor is jj run outside this library unless it goes through the wrapper
share/jj-wrapper/jj first on PATH, which sets the same environment with jj_env);
git calls get JJ_CONFIG only, because git reads XDG_CONFIG_HOME for its own config."""

from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import quote

# Loaded by path: tests load this module by path, with share/ not on sys.path.
_jj_env_spec = importlib.util.spec_from_file_location("codeteam_jj_env",
                                                      Path(__file__).resolve().with_name("jj_env.py"))
_jj_env_module = importlib.util.module_from_spec(_jj_env_spec)
_jj_env_spec.loader.exec_module(_jj_env_module)
jj_env = _jj_env_module.jj_env

JJ = "/opt/homebrew/bin/jj"
# The one git call (check-attr) reads the repository's merge attributes, which jj has no command for.
GIT = "/opt/homebrew/bin/git"
MIN_VERSION = (0, 47, 1)
# Every call passes this so a command that would open an editor fails instead of
# waiting on a terminal nobody watches. The value is a TOML string: jj 0.47.1 refuses
# a bare false, which TOML reads as a boolean.
NO_EDITOR = ("--config", 'ui.editor="false"')
# Beside the team's jj config: jj keeps each repository's config in <it>/jj/repos/<id>/ (S-6, team/settled.md).
CONFIG_HOME = "jj-config-home"
LOCK_NAME = "codeteam-folder-add.lock"
# Per-zone files in .jj: the ZIT lock and the change ID of the zone's last squash.
ZIT_LOCK_PREFIX = "codeteam-zit-"
SQUASH_PREFIX = "codeteam-squash-"

_VERSION = re.compile(r"jj (\d+)\.(\d+)\.(\d+)")
_UNION_MERGE_ARGS = (
    """merge-args = ["-c", 'git merge-file -p --union "$0" "$1" "$2" > "$3"', "$left", "$base", "$right", "$output"]"""
)


class JjError(Exception):
    pass


class FoldersOpen(JjError):
    def __init__(self, zone, folders):
        super().__init__(f"zone {zone} has folders open on the commits it would rewrite: {', '.join(folders)}; it waits until they have joined and zit has passed")
        self.folders = tuple(folders)


class Divergent(JjError):
    def __init__(self, change_id, commits):
        self.change_id = change_id
        self.commits = tuple(commits)
        super().__init__(f"change {change_id} is divergent: commits {', '.join(self.commits)}; nothing moved: "
                         "abandon the stale one (jj abandon <commit>), then run squash again")


def _run(command, args, cwd, config, run, *, config_home=False):
    config = Path(config)
    if not config.is_file():
        raise JjError(f"no jj config at {config}")
    # jj settings live only in the team's config file, which JJ_CONFIG points to;
    # `jj config set` writes under ~/.config/jj, so no call uses it (R-27, docs/RULINGS.md).
    # JJ_CONFIG does not cover the per-repository config jj writes, for a repository that has one, on every
    # command in it, so with
    # config_home the environment comes from jj_env, which also points XDG_CONFIG_HOME at CONFIG_HOME beside the
    # config (S-6, team/settled.md).
    env = jj_env(config, os.environ, CONFIG_HOME) if config_home else {**os.environ, "JJ_CONFIG": str(config)}
    try:
        result = (run or subprocess.run)([*command, *args], cwd=str(cwd), env=env,
                                         capture_output=True, text=True, stdin=subprocess.DEVNULL)
    except FileNotFoundError as error:
        # subprocess raises the same error for a missing cwd as for a missing program.
        if not Path(cwd).is_dir():
            raise JjError(f"no folder at {cwd}") from error
        raise JjError(f"{command[0]} not found") from error
    if result.returncode:
        raise JjError(f"{Path(command[0]).name} {' '.join(args[:2])} exited {result.returncode}: "
                      f"{result.stderr.strip()}")
    return result


def _jj(args, cwd, config, run):
    """Run one jj command; every jj call in this module goes through here."""
    return _run((JJ, *NO_EDITOR), args, cwd, config, run, config_home=True)


def _git(args, cwd, config, run):
    """Run one git command with JJ_CONFIG set and the same errors as a jj command; XDG_CONFIG_HOME passes through."""
    return _run((GIT,), args, cwd, config, run)


def require_version(cwd, *, config, run=None) -> tuple[int, int, int]:
    """Return jj's version, refusing one below MIN_VERSION or one that cannot be read."""
    output = _jj(["--version"], cwd, config, run).stdout.strip()
    match = _VERSION.match(output)
    if not match:
        raise JjError(f"cannot read jj version from {output!r}; need 0.47.1 or later")
    version = tuple(int(part) for part in match.groups())
    if version < MIN_VERSION:
        raise JjError(f"jj {'.'.join(map(str, version))} found; need 0.47.1 or later")
    return version


def setup_repo(repo, *, config, base, remote="origin", run=None) -> bool:
    """Make repo a jj repository tracking base; return True if it ran the init."""
    repo = Path(repo)
    require_version(repo, config=config, run=run)
    initialized = not (repo / ".jj").is_dir()
    if initialized:
        # Colocated so the existing git repository and its tools keep working on the same commits.
        _jj(["git", "init", "--colocate"], repo, config, run)
    # Without tracking, `jj git push` refuses the bookmark (trial finding 6).
    _jj(["bookmark", "track", f"{base}@{remote}"], repo, config, run)
    return initialized


@contextmanager
def _exclusive(path):
    # Closing the file releases the flock, on error too.
    with open(path, "a") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        yield


@contextmanager
def _try_exclusive(path):
    # Yields whether the lock was taken; never waits, so a held ZIT lock postpones a zone's move (§9.3).
    with open(path, "a") as handle:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            taken = True
        except BlockingIOError:
            taken = False
        yield taken


def _jj_dir(repo):
    jj_dir = Path(repo) / ".jj"
    if not jj_dir.is_dir():
        raise JjError(f"no jj repository at {repo}")
    return jj_dir


def _add_folder(repo, cwd, folder, name, zone, paths, config, run, lock):
    repo = Path(repo)
    if not paths:
        raise ValueError("a folder needs at least one sparse path")
    if not name:
        raise ValueError("a folder name is required")
    _jj_dir(repo)
    require_version(repo, config=config, run=run)
    # §4.1: folders are made one at a time; the lock covers the add and its sparse set.
    with (lock or _exclusive)(repo / ".jj" / LOCK_NAME):
        _jj(["workspace", "add", str(folder), "--name", name, "-r", zone, "--sparse-patterns", "empty"],
            cwd, config, run)
        _jj(["sparse", "set", *(arg for path in paths for arg in ("--add", path))], folder, config, run)


def add_zone_folder(repo, folder, name, zone, paths, *, config, run=None, lock=None) -> None:
    """Make a zone folder at the zone bookmark, holding only paths."""
    _add_folder(repo, repo, folder, name, zone, paths, config, run, lock)


def add_request_folder(repo, zone_folder, folder, name, zone, paths, *, config, run=None, lock=None) -> None:
    """Make a request folder from the zone's folder at the zone's newest commit, holding only paths."""
    _add_folder(repo, zone_folder, folder, name, zone, paths, config, run, lock)


def widen_folder(folder, paths, *, config, run=None) -> tuple[str, ...]:
    """Add to the folder's sparse set each of paths it lacks, in order, with one `sparse set`; return those added.
    Never removes a path. Paths compare stripped of spaces and a trailing "/", as `sparse list` prints them."""
    require_version(folder, config=config, run=run)
    have = {line.strip().rstrip("/") for line in _jj(["sparse", "list"], folder, config, run).stdout.splitlines()}
    missing = tuple(p for p in (path.strip().rstrip("/") for path in paths) if p not in have)
    if missing:
        _jj(["sparse", "set", *(arg for path in missing for arg in ("--add", path))], folder, config, run)
    return missing


def remove_folder(cwd, name, *, config, run=None) -> None:
    """Remove the named workspace, deleting its folder and git worktree; jj needs the name (trial 1, S4).

    When jj still tracks the workspace but its folder is gone, `jj workspace remove` fails with "Cannot access
    workspace"; then the workspace is forgotten in jj and its git worktree entry removed. A remove error of another
    kind, a root lookup that fails or prints nothing, or a folder that still exists raises the remove's error; a
    failing forget raises its own error and a failing git step a JjError saying jj forgot the workspace. An unknown
    name is jj's no-op.

    In a sparse folder `git status` lists every file outside the sparse paths as deleted (` D`), so those lines are
    not unsaved work (jj-land-publish-hand1.log:59-61).
    """
    if not name:
        raise ValueError("a folder name is required")
    require_version(cwd, config=config, run=run)
    try:
        _jj(["workspace", "remove", name], cwd, config, run)
        return
    except JjError as error:
        # jj 0.47.1 exits 1 with this text when the workspace's folder is gone, and only `workspace forget` clears
        # it. The text only triggers the check: the folder's own path decides (`workspace root --name` still
        # prints it, exit 0, when the folder is gone).
        if "Cannot access workspace" not in str(error):
            raise
        remove_error = error
    try:
        root = _jj(["workspace", "root", "--name", name], cwd, config, run).stdout.strip()
    except JjError:
        raise remove_error
    if not root or (Path(cwd) / root).is_dir():
        raise remove_error
    _jj(["workspace", "forget", name], cwd, config, run)
    # forget leaves git's worktree entry behind. `git worktree remove <path>` drops only this one; `prune` would
    # drop every missing entry in the repository, a tree on an unmounted disk included (D371). Without --force,
    # git refuses a folder that reappeared with changes instead of deleting it.
    try:
        _git(["worktree", "remove", root], cwd, config, run)
    except JjError as error:
        raise JjError(f"jj forgot workspace {name}, but git worktree remove failed: {error}") from error


@dataclass(frozen=True)
class JoinResult:
    status: str  # "joined", "moved" or "conflicted"
    conflicts: dict  # conflicted commit ID -> its conflicted paths


@dataclass(frozen=True)
class Squash:
    change_id: str
    commit_id: str
    conflicted: bool


@dataclass(frozen=True)
class MergeCheck:
    clean: bool
    paths: tuple


# One line of `jj resolve --list`: the path, then "<n>-sided conflict" (trial 2, jj-trial-2.log:242-243).
_CONFLICT_LINE = re.compile(r"^(.+?)\s+\d+-sided conflict")
# jj names the commit `jj new --no-edit` made only in its "Created new commit" line (jj-trial-2.log:326-327,
# :535-536). Both streams are searched because that log merges them and cannot show which one jj writes.
_CREATED = re.compile(r"^Created new commit (\S+)\s", re.MULTILINE)
_LIST_COMMITS = 'commit_id ++ "\\n"'
# In jj 0.47.1 working_copies is a list of workspace refs and name() gives the workspace name (checked in scratch: WO-a-1).
_FOLDER_NAMES = 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'


def _zone_file(repo, prefix, zone, suffix=""):
    # Quoted so a zone name holding "/" stays one file in .jj.
    return Path(repo) / ".jj" / f"{prefix}{quote(zone, safe='')}{suffix}"


@contextmanager
def zit_lock(repo, zone, *, lock=None):
    """Hold the zone's ZIT lock: join, squash, rework and withdraw take it (bin/land_v55/jj_withdraw.py's jj_withdraw), so they never overlap each other, and wait while the coordinator holds it for the zone's ZITs (SPEC v5.5 §5.1, §6.2); move_zones, and codeteam-land squash-withdraw (which holds it across its checks and the withdraw and tells jj_withdraw not to take it again), only try it and never wait."""
    if not zone:
        raise ValueError("a zone name is required")
    _jj_dir(repo)
    with (lock or _exclusive)(_zone_file(repo, ZIT_LOCK_PREFIX, zone, ".lock")):
        yield


def _log(cwd, revset, template, config, run):
    return _jj(["log", "--no-graph", "-r", revset, "-T", template], cwd, config, run).stdout


def _conflicted_paths(cwd, revision, config, run):
    # Called only on a commit known to conflict: on a clean one jj exits 2 (jj-trial-2.log:262-264).
    paths = []
    for line in _jj(["resolve", "--list", "-r", revision], cwd, config, run).stdout.splitlines():
        if not line.strip():
            continue
        match = _CONFLICT_LINE.match(line)
        if not match:
            raise JjError(f"cannot read jj resolve --list line {line!r}")
        paths.append(match.group(1))
    return tuple(paths)


def _created(result):
    match = _CREATED.search(result.stderr) or _CREATED.search(result.stdout)
    if not match:
        # No ID means no safe abandon: a guessed revset could hit another commit. jj's output names it instead.
        output = result.stderr.strip() or result.stdout.strip()
        raise JjError(f"cannot read the new commit from jj new; it was left in place: {output!r}")
    return match.group(1)


def join(repo, request_folder, request, zone, *, config, run=None, lock=None) -> JoinResult:
    """Bring a request's commits onto its zone: rebase if the zone moved, else move the zone bookmark (SPEC v5.5 §5.2, §5.3)."""
    if not request:
        raise ValueError("a request revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    _jj_dir(repo)
    require_version(request_folder, config=config, run=run)
    with zit_lock(repo, zone, lock=lock):
        moved = bool(_log(request_folder, f"{request}..{zone}", _LIST_COMMITS, config, run).strip())
        if moved:
            _jj(["rebase", "-b", request, "-o", zone], request_folder, config, run)
        scan = _log(request_folder, f"{zone}..{request}", 'if(conflict, commit_id ++ "\\n")', config, run)
        conflicts = {commit: _conflicted_paths(request_folder, commit, config, run)
                     for commit in scan.split()}
        if moved:
            # The request now sits on commits its tests never saw: G1 runs again before the join (§5.2).
            return JoinResult("moved", conflicts)
        if conflicts:
            return JoinResult("conflicted", conflicts)
        # The request descends from the zone here, so the move is forward and needs no --allow-backwards.
        _jj(["bookmark", "move", zone, "--to", request], request_folder, config, run)
        return JoinResult("joined", {})


def _recorded(state):
    # The change ID in the zone's S-2 record, or "" when it has none.
    return state.read_text().strip() if state.is_file() else ""


_PLACES = ("published", "current", "behind")


def _squash_place(squash_id, output) -> tuple[str, str | None]:
    # Each line is one visible commit of the squash's change: "<commit> <place>". No line: the change is gone;
    # more than one: jj sees the change as divergent, and any write to it would fail or pick one of them.
    places = []
    for line in filter(str.strip, output.splitlines()):
        fields = line.split()
        if len(fields) != 2 or fields[1] not in _PLACES:
            raise JjError(f"cannot read the squash's place from {line!r}")
        places.append(fields)
    if len(places) > 1:
        raise Divergent(squash_id, [commit for commit, _ in places])
    if not places:
        return "gone", None
    return places[0][1], places[0][0]


def _read_place(zone_folder, squash_id, origin, config, run):
    # Where each commit of the squash's change sits against origin: in it (published), on it (current), or on an
    # older base origin has moved past (behind). change_id() matches every visible commit, where a bare change ID
    # fails on a divergent one without naming them.
    output = _log(zone_folder, f"change_id({squash_id})",
                  f'commit_id ++ " " ++ if(self.contained_in("::{origin}"), "published", '
                  f'if(self.contained_in("{origin}::"), "current", "behind")) ++ "\\n"', config, run)
    return _squash_place(squash_id, output)


def _squash_out(state, zone_folder, origin, config, run):
    # One squash out per zone at a time (settled S-2): the last one is out while it exists and origin lacks it,
    # whether it sits on origin or behind it. A divergent one is out too: this only reads, so one divergent zone
    # does not stop a caller acting on the others; rework refuses it.
    previous = _recorded(state)
    if not previous:
        return ""
    try:
        place, _ = _read_place(zone_folder, previous, origin, config, run)
    except Divergent:
        return previous
    return previous if place in ("current", "behind") else ""


def _refuse_squash_out(state, zone_folder, origin, zone, config, run):
    previous = _squash_out(state, zone_folder, origin, config, run)
    if previous:
        raise JjError(f"zone {zone} already has a squash out: {previous}")


def squash_out(repo, zone_folder, origin, zone, *, config, run=None) -> str | None:
    """Return the change ID of the zone's squash out, or None; zone is the zone bookmark name ("zone/<zone>" from codeteam-land).

    The same rule squash refuses on (settled S-2): a squash on origin, behind it or divergent is out; one gone or in
    origin is not. Never raises Divergent. Takes no lock: a caller acting on the answer holds zit_lock(repo, zone)
    around both, since the flock is not re-entrant.
    """
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    _jj_dir(repo)
    require_version(zone_folder, config=config, run=run)
    return _squash_out(_zone_file(repo, SQUASH_PREFIX, zone), zone_folder, origin, config, run) or None


def _refuse_open_folders(zone_folder, rewritten, zone, config, run):
    # A folder whose working copy sits on these commits would be rewritten under its agent, which SPEC v5.5 §9.4
    # forbids (settled S-26). `~ @` leaves out the zone folder's own working copy, which the caller moves itself.
    names = _log(zone_folder, f"{rewritten} & working_copies() ~ @", _FOLDER_NAMES, config, run)
    folders = tuple(dict.fromkeys(line.strip() for line in names.splitlines() if line.strip()))
    if folders:
        raise FoldersOpen(zone, folders)


def _make_squash(zone_folder, origin, zone, message, config, run):
    squash_id = _created(_jj(["new", origin, "--no-edit", "-m", message], zone_folder, config, run))
    try:
        # -u keeps the squash's own message; without it jj opens the editor and fails (jj-trial-2.log:330-336).
        _jj(["squash", "--from", f"{origin}..{zone}", "--into", squash_id, "-u"], zone_folder, config, run)
    except JjError:
        _jj(["abandon", squash_id], zone_folder, config, run)
        raise
    return squash_id


def squash(repo, zone_folder, origin, zone, message, *, config, run=None, lock=None) -> Squash:
    """Squash the zone's changes since origin into one new commit on origin and put the zone on it (SPEC v5.5 §7.1); raises FoldersOpen while another folder's working copy sits on the commits it would rewrite."""
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    if not message:
        raise ValueError("a squash message is required")
    _jj_dir(repo)
    require_version(zone_folder, config=config, run=run)
    state = _zone_file(repo, SQUASH_PREFIX, zone)
    with zit_lock(repo, zone, lock=lock):
        _refuse_squash_out(state, zone_folder, origin, zone, config, run)
        if not _log(zone_folder, f"{origin}..{zone}", _LIST_COMMITS, config, run).strip():
            raise JjError(f"zone {zone} has nothing to squash since {origin}")
        _refuse_open_folders(zone_folder, f"roots({origin}..{zone})::", zone, config, run)
        squash_id = _make_squash(zone_folder, origin, zone, message, config, run)
        made = _read_squash(zone_folder, squash_id, config, run)
        # The full change ID: a short one can become ambiguous as the repository grows.
        state.write_text(made.change_id + "\n")
        # The S-2 record is written before the zone moves onto the squash, so no failure after it can leave the
        # zone on an unrecorded squash; bookmark set and new do not rewrite the squash, so the IDs read above stay valid.
        _jj(["bookmark", "set", zone, "-r", squash_id], zone_folder, config, run)
        _jj(["new", squash_id], zone_folder, config, run)
        return made


def _read_squash(zone_folder, squash_id, config, run):
    line = _log(zone_folder, squash_id,
                'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"',
                config, run)
    fields = line.split()
    if len(fields) != 3 or fields[2] not in ("conflicted", "clean"):
        # jj squash has already moved the zone's changes into squash_id (and, for a new squash, the zone bookmark
        # back to origin, jj-trial-2.log S8), so the error names the commit that now holds them.
        raise JjError(f"cannot read the squash from {line!r}; the zone's changes were left in {squash_id}")
    return Squash(fields[0], fields[1], fields[2] == "conflicted")


def _refuse_unplaced(zone_folder, squash_id, origin, zone, config, run):
    # Only a squash whose one commit sits on origin is reworked. One already in origin is published: rewriting it
    # would move the base with it (settled S-1). One behind origin would be folded onto the old base, and with a
    # view of the repository older than the zone's move jj would leave the change with two visible commits.
    # A divergent change raises Divergent from the read.
    place, commit = _read_place(zone_folder, squash_id, origin, config, run)
    if place in ("gone", "published"):
        raise JjError(f"zone {zone} has no squash out to rework: {squash_id}")
    if place == "behind":
        # Request folders open on the squash hold the zone's move back, so they are reported first, as FoldersOpen:
        # the caller waits for them to join rather than retrying a move that cannot happen yet.
        _refuse_open_folders(zone_folder, f"{squash_id}::", zone, config, run)
        raise JjError(f"zone {zone}'s squash {squash_id} is at {commit}, not on {origin}: {origin} has moved and "
                      f"the zone has not been moved onto it yet; nothing moved: run squash again once the zone is on "
                      f"{origin} (codeteam-land moves it after a publish, or at the next queue-run pass once its "
                      "request folders have joined)")


def rework(repo, zone_folder, origin, zone, *, config, run=None, lock=None, message=None) -> Squash:
    """Fold the zone's commits made since its squash into that squash: same change ID, new commit ID (SPEC v5.5 §7.4, settled S-2); refuses, before any write, a squash gone, in origin or behind it (origin moved and the zone has not been moved onto it), and raises Divergent for a squash whose change has more than one visible commit; raises FoldersOpen while another folder's working copy sits on the squash or its descendants; given a message, also sets it as the squash's description (with nothing to fold, without a fold, but with the same bookmark and @ steps), and raises ValueError for an empty or blank one."""
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    # `jj describe -m ""` sets an empty description, which would wipe the squash's message, so an empty or blank message is refused.
    if message is not None and not message.strip():
        raise ValueError("a rework message must not be empty")
    _jj_dir(repo)
    require_version(zone_folder, config=config, run=run)
    with zit_lock(repo, zone, lock=lock):
        squash_id = _recorded(_zone_file(repo, SQUASH_PREFIX, zone))
        if not squash_id:
            raise JjError(f"zone {zone} has no squash to rework")
        _refuse_unplaced(zone_folder, squash_id, origin, zone, config, run)
        # With nothing to fold jj prints "Nothing changed." and exits 0 (jj-land-publish-hand1.log:190-192), so ask first.
        # A new message alone is still a rework, so only nothing to fold and no message is refused.
        folds = bool(_log(zone_folder, f"{squash_id}..{zone}", _LIST_COMMITS, config, run).strip())
        if not folds and message is None:
            raise JjError(f"zone {zone} has nothing to fold into {squash_id}")
        # Both paths meet here before any write. Each rewrites the squash itself (the fold by squashing into it, the
        # message alone by describing it), so every descendant of it moves (a folder cut from the squash is a child of
        # it, not of the work above).
        _refuse_open_folders(zone_folder, f"{squash_id}::", zone, config, run)
        if folds:
            # The squash keeps its change ID, so the S-2 record stays right, and an unsaved edit in the folder is
            # kept (jj-land-publish-hand1.log:148-152, :177-180). With -u the squash keeps its own description
            # (jj 0.47.1).
            _jj(["squash", "--from", f"{squash_id}..{zone}", "--into", squash_id, "-u"], zone_folder, config, run)
        # On both paths the zone bookmark and the folder's @ end on the squash. The bookmark set only moves forward:
        # with nothing to fold the zone is already in ::squash.
        _jj(["bookmark", "set", zone, "-r", squash_id], zone_folder, config, run)
        if _log(zone_folder, "@-", 'change_id ++ "\\n"', config, run).strip() != squash_id:
            _jj(["new", squash_id], zone_folder, config, run)
        if message is not None:
            # Described last, so a failed squash leaves the description as it was. On jj 0.47.1 describe rewrites
            # the squash (same change ID, new commit ID) and carries the zone bookmark on it and the @ child above it
            # onto the rewritten squash; the same text again prints "Nothing changed." and exits 0. One argv
            # element, never a shell: jj 0.47.1 refuses `-m "-x..."` as an unexpected argument (exit 2) but takes
            # `--message=-x...` as the value.
            _jj(["describe", squash_id, f"--message={message}"], zone_folder, config, run)
        return _read_squash(zone_folder, squash_id, config, run)


def show(cwd, change_id, *, config, approved=None, run=None) -> str:
    """Return the change's diff, or with approved only what changed since that commit (SPEC v5.5 §7.4)."""
    if not change_id:
        raise ValueError("a change ID is required")
    require_version(cwd, config=config, run=run)
    args = ["show", change_id] if approved is None else ["interdiff", "--from", approved, "--to", change_id]
    return _jj(args, cwd, config, run).stdout


def unchanged_since(cwd, change_id, approved, *, config, run=None) -> bool:
    """True if the change holds the same diff as the approved commit, so its approval stands (settled S-3)."""
    if not change_id:
        raise ValueError("a change ID is required")
    if not approved:
        raise ValueError("an approved commit ID is required")
    require_version(cwd, config=config, run=run)
    return _jj(["interdiff", "--from", approved, "--to", change_id], cwd, config, run).stdout.strip() == ""


def resolve_revision(cwd, revision, *, config, run=None) -> tuple[str, str]:
    """Return the revision's full change ID and current commit ID; JjError for a revision naming no change or several."""
    if not revision:
        raise ValueError("a revision is required")
    require_version(cwd, config=config, run=run)
    output = _log(cwd, revision, 'change_id ++ " " ++ commit_id ++ "\\n"', config, run)
    lines = output.splitlines()
    fields = lines[0].split() if len(lines) == 1 else []
    if len(fields) != 2:
        raise JjError(f"cannot resolve {revision} to one change: {output.strip()!r}")
    return fields[0], fields[1]


def put_folder_on(folder, revision, *, config, run=None) -> None:
    """Put the folder's working copy on a new empty change on top of the revision; takes no lock."""
    if not revision:
        raise ValueError("a revision is required")
    require_version(folder, config=config, run=run)
    _jj(["new", revision], folder, config, run)


def would_merge(cwd, integration, squash, message, *, config, run=None) -> MergeCheck:
    """Try the squash onto integration in a throwaway merge commit and report its conflicts; moves no bookmark."""
    if not integration:
        raise ValueError("an integration revision is required")
    if not squash:
        raise ValueError("a squash revision is required")
    if not message:
        raise ValueError("a merge message is required")
    require_version(cwd, config=config, run=run)
    merge = _created(_jj(["new", integration, squash, "--no-edit", "-m", message], cwd, config, run))
    try:
        word = _log(cwd, merge, 'if(conflict, "conflicted", "clean") ++ "\\n"', config, run).strip()
        if word == "clean":
            return MergeCheck(True, ())
        if word == "conflicted":
            return MergeCheck(False, _conflicted_paths(cwd, merge, config, run))
        raise JjError(f"cannot read the merge's state from {word!r}")
    finally:
        _jj(["abandon", merge], cwd, config, run)


# One line of `jj resolve --list` with its description kept: "DECISIONS.md    2-sided conflict" (jj-land-publish-hand1.log:249).
_CONFLICT_DESCRIBED = re.compile(r"^(.+?)\s+(\d+-sided conflict.*)$")
# git merge-file takes exactly two sides and a base, so only a plain 2-sided conflict can be unioned; one
# "including 1 deletion" (jj-land-publish-hand2.log:482) cannot.
_UNION_CANDIDATE = "2-sided conflict"


def _conflict_lines(cwd, revision, config, run):
    lines = []
    for line in _jj(["resolve", "--list", "-r", revision], cwd, config, run).stdout.splitlines():
        if not line.strip():
            continue
        match = _CONFLICT_DESCRIBED.match(line)
        if not match:
            raise JjError(f"cannot read jj resolve --list line {line!r}")
        lines.append((match.group(1), match.group(2).strip()))
    return lines


def union_paths(repo, paths, *, config, run=None) -> tuple:
    """Return the paths whose git merge attribute is union, in the order given; codeteam's rules live in .git/info/attributes."""
    if not paths:
        return ()
    output = _git(["check-attr", "-z", "merge", "--", *paths], repo, config, run).stdout
    # -z prints "path\0merge\0value\0" per path (jj-land-publish-hand1.log:21); the last NUL leaves one empty field.
    fields = output.split("\0")
    triples = fields[:-1]
    if fields[-1] or len(triples) % 3 or any(attribute != "merge" for attribute in triples[1::3]):
        raise JjError(f"cannot read git check-attr output {output!r}")
    union = {path for path, value in zip(triples[0::3], triples[2::3]) if value == "union"}
    return tuple(path for path in paths if path in union)


def _union_step(repo, cwd, revision, config, run):
    # Resolve with the union tool every conflicted path git marks union; return (resolved, the rest), in jj's order.
    # cwd is a folder's root and every folder mirrors the repository's layout, so jj's paths are git's paths in repo.
    listed = _conflict_lines(cwd, revision, config, run)
    candidates = [path for path, description in listed if description == _UNION_CANDIDATE]
    union = set(union_paths(repo, candidates, config=config, run=run))
    resolved = tuple(path for path, _ in listed if path in union)
    for path in resolved:
        _jj(["resolve", "-r", revision, "--tool", "union", path], cwd, config, run)
    return resolved, tuple(path for path, _ in listed if path not in union)


def _state(cwd, revision, config, run):
    word = _log(cwd, revision, 'if(conflict, "conflicted", "clean") ++ "\\n"', config, run).strip()
    if word not in ("clean", "conflicted"):
        raise JjError(f"cannot read the state of {revision} from {word!r}")
    return word


@dataclass(frozen=True)
class Landing:
    landed: bool
    position: str | None  # integration's commit ID after the landing, None when it did not land
    conflicts: tuple  # paths still conflicted after the union step
    resolved: tuple  # paths the union step resolved


def _settle_merge(repo, cwd, merge, config, run):
    # Returns (resolved, left) for the landing merge.
    if _state(cwd, merge, config, run) == "clean":
        return (), ()
    resolved, left = _union_step(repo, cwd, merge, config, run)
    if not resolved:
        return (), left
    if _state(cwd, merge, config, run) == "clean":
        return resolved, ()
    return resolved, tuple(path for path, _ in _conflict_lines(cwd, merge, config, run))


def land(repo, cwd, integration, squash, message, *, config, run=None) -> Landing:
    """Merge the squash onto integration, union-resolve what git marks union, and move integration only if clean (SPEC v5.5 §8.1, §14.2)."""
    if not integration:
        raise ValueError("an integration revision is required")
    if not squash:
        raise ValueError("a squash revision is required")
    if not message:
        raise ValueError("a merge message is required")
    require_version(cwd, config=config, run=run)
    merge = _created(_jj(["new", integration, squash, "--no-edit", "-m", message], cwd, config, run))
    try:
        resolved, left = _settle_merge(repo, cwd, merge, config, run)
        if not left:
            _jj(["bookmark", "move", integration, "--to", merge], cwd, config, run)
    except JjError:
        # Until integration points at it the merge is a stray head; abandoned, as would_merge does.
        _jj(["abandon", merge], cwd, config, run)
        raise
    if left:
        _jj(["abandon", merge], cwd, config, run)
        return Landing(False, None, left, resolved)
    # The integration folder onto the landed merge (§8.1; jj-land-publish-hand1b.log:17-22).
    _jj(["new", integration], cwd, config, run)
    return Landing(True, _log(cwd, integration, _LIST_COMMITS, config, run).strip(), (), resolved)


def reset_integration(cwd, integration, origin, *, config, run=None) -> str:
    """Put integration and its folder back on origin after a failed landing and abandon that landing's merge (SPEC v5.5 §8.3)."""
    if not integration:
        raise ValueError("an integration revision is required")
    if not origin:
        raise ValueError("an origin revision is required")
    require_version(cwd, config=config, run=run)
    stale = _log(cwd, f"{integration} & merges() ~ ::{origin}", 'change_id ++ "\\n"', config, run).strip()
    # jj refuses a backwards move without the flag (jj-land-publish-hand1.log:272-278).
    _jj(["bookmark", "set", integration, "-r", origin, "--allow-backwards"], cwd, config, run)
    _jj(["new", integration], cwd, config, run)
    if stale:
        # Left alone, the failed merge stays a head that a later §9.3 rebase carries and jj reports conflicted
        # (jj-land-publish-hand1.log:397-398, :411). Its parent, the squash, is not touched.
        _jj(["abandon", stale], cwd, config, run)
    return _log(cwd, integration, _LIST_COMMITS, config, run).strip()


class PublishRefused(JjError):
    def __init__(self, base, expected, position):
        super().__init__(f"base {base} is at {position}, not {expected}; nothing moved")
        self.base = base
        self.expected = expected
        self.position = position


def publish(cwd, base, integration, expected, *, config, run=None) -> str:
    """Move the base bookmark to integration only if it is still at expected; push nothing (SPEC v5.5 §8.4, settled S-1, S-5)."""
    if not base:
        raise ValueError("a base revision is required")
    if not integration:
        raise ValueError("an integration revision is required")
    if not expected:
        raise ValueError("an expected base commit is required")
    require_version(cwd, config=config, run=run)
    target = _log(cwd, integration, _LIST_COMMITS, config, run).strip()
    position = _log(cwd, base, _LIST_COMMITS, config, run).strip()
    if position != expected:
        raise PublishRefused(base, expected, position)
    # --from makes the move conditional in the same jj operation; when the base has moved jj prints
    # "No bookmarks to update." and exits 0 (jj-land-publish-hand1.log:219-231), so the position is read back.
    _jj(["bookmark", "move", base, "--from", expected, "--to", target], cwd, config, run)
    position = _log(cwd, base, _LIST_COMMITS, config, run).strip()
    if position != target:
        raise PublishRefused(base, expected, position)
    return target


@dataclass(frozen=True)
class ZoneMove:
    status: str  # "moved", "later" (ZIT lock held), "requests" (a request folder sits on the work) or "failed"
    conflicts: dict  # commit ID -> paths still conflicted after the union step, oldest commit first
    squash: str | None  # None, "unchanged", "changed", "conflicted" or "pending"
    squash_commit: str | None
    error: str | None


def _settle_moved(repo, folder, work, config, run):
    changes = _jj(["log", "--no-graph", "--reversed", "-r", work, "-T", 'if(conflict, change_id ++ "\\n")'],
                  folder, config, run).stdout.split()
    if not changes:
        return {}
    # Resolving a parent can clear its descendants (jj-land-publish-hand1.log:390-396), so each change is checked again in turn.
    for change in changes:
        if _state(folder, change, config, run) == "conflicted":
            _union_step(repo, folder, change, config, run)
    commits = _jj(["log", "--no-graph", "--reversed", "-r", work, "-T", 'if(conflict, commit_id ++ "\\n")'],
                  folder, config, run).stdout.split()
    return {commit: tuple(path for path, _ in _conflict_lines(folder, commit, config, run)) for commit in commits}


def _squash_after_move(repo, folder, origin, zone, approved, config, run):
    # Returns (squash state, squash commit ID) for ZoneMove.
    squash_id = _recorded(_zone_file(repo, SQUASH_PREFIX, zone))
    if not squash_id:
        return None, None
    line = _log(folder, f"present({squash_id}) ~ ::{origin}",
                'commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"', config, run)
    fields = line.split()
    if not fields:
        # It reached origin, or is gone: no squash out.
        return None, None
    if len(fields) != 2 or fields[1] not in ("conflicted", "clean"):
        raise JjError(f"cannot read the squash {squash_id} from {line!r}")
    if fields[1] == "conflicted":
        return "conflicted", fields[0]
    if not approved:
        return "pending", fields[0]
    # Settled S-3: an empty interdiff means the approval stands for the moved squash.
    unchanged = not _jj(["interdiff", "--from", approved, "--to", squash_id], folder, config, run).stdout.strip()
    return ("unchanged" if unchanged else "changed"), fields[0]


def _move_zone(repo, folder, origin, zone, approved, config, run):
    # Every command runs in the zone's folder so jj snapshots its unsaved edits before rewriting (jj-land-publish-hand1.log:336-356).
    # `@` is the folder's working copy, so a folder with no work of its own also lands on origin.
    squash_id = _recorded(_zone_file(repo, SQUASH_PREFIX, zone))
    if squash_id:
        # A divergent squash raises Divergent here, before the rebase below rewrites anything; read after the move
        # it would fail with the zone already moved.
        _read_place(folder, squash_id, origin, config, run)
    work = f"{origin}..({zone} | @)"
    # A request folder's working copy on this work would be moved under its agent by rebase -s (jj-land-publish-hand1.log:336-361),
    # which §9.4 forbids; the zone moves at a later call, once its requests have joined.
    if _log(folder, f"roots({work}):: & working_copies() ~ @", _LIST_COMMITS, config, run).strip():
        return ZoneMove("requests", {}, None, None, None)
    _jj(["rebase", "-s", f"roots({work})", "-o", origin], folder, config, run)
    conflicts = _settle_moved(repo, folder, work, config, run)
    if not _log(folder, f"{origin}..{zone}", _LIST_COMMITS, config, run).strip():
        # The zone has nothing of its own, so the move is forward (jj-land-publish-hand1.log:557-561).
        _jj(["bookmark", "move", zone, "--to", origin], folder, config, run)
    squash_state, squash_commit = _squash_after_move(repo, folder, origin, zone, approved, config, run)
    return ZoneMove("moved", conflicts, squash_state, squash_commit, None)


def move_zones(repo, origin, folders, *, config, approved=None, run=None, try_lock=None) -> dict:
    """Rebase every zone's work and folder onto the published origin, zone by zone, in folders' order (SPEC v5.5 §9.2, §9.3)."""
    if not origin:
        raise ValueError("an origin revision is required")
    if not all(folders):
        raise ValueError("a zone name is required")
    _jj_dir(repo)
    require_version(repo, config=config, run=run)
    moves = {}
    for zone, folder in folders.items():
        with (try_lock or _try_exclusive)(_zone_file(repo, ZIT_LOCK_PREFIX, zone, ".lock")) as held:
            if not held:
                moves[zone] = ZoneMove("later", {}, None, None, None)
                continue
            try:
                moves[zone] = _move_zone(repo, folder, origin, zone, (approved or {}).get(zone), config, run)
            except JjError as error:
                # One zone's failure is reported for it alone; the next zones still move.
                moves[zone] = ZoneMove("failed", {}, None, None, str(error))
    return moves


def _toml_string(value):
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + re.sub(r"[\x00-\x1f\x7f]", lambda m: f"\\u{ord(m.group()):04x}", escaped) + '"'


def _revset_string(value):
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + re.sub(r"[\x00-\x1f\x7f]", lambda m: f"\\x{ord(m.group()):02x}", escaped) + '"'


def config_text(*, user_name, user_email, base_bookmark, auto_track=()) -> str:
    """Return the team's jj config text.

    The base bookmark is the one bookmark, besides trunk and tags, made an immutable head, whether it is a local
    bookmark or is on a git remote (jj excludes its @git copy by default). An empty base_bookmark raises ValueError.

    The [ui] editor line makes describe or commit without -m fail with a codeteam message instead of opening an editor.
    """
    if not base_bookmark:
        raise ValueError("a base bookmark is required")
    lines = ["[user]", f"name = {_toml_string(user_name)}", f"email = {_toml_string(user_email)}", "",
             "[snapshot]", "auto-update-stale = true"]
    if auto_track:
        fileset = " | ".join('glob:"' + glob.replace("\\", "\\\\").replace('"', '\\"') + '"' for glob in auto_track)
        lines.append(f"auto-track = {_toml_string(fileset)}")
    # Without it an agent's jj describe/commit without -m waits on an editor nobody sees. A TOML string because
    # jj 0.47.1 refuses a bare false; jj splits it with shell quoting (checked on real jj 0.47.1).
    lines += ["", "[ui]", "editor = \"sh -c 'echo codeteam: jj has no editor for agents, give the message with -m >&2; exit 1'\""]
    # jj 0.47.1's default immutable_heads() includes untracked_remote_bookmarks(), so a plain git push of a zone or
    # integration bookmark would freeze its commits; the alias makes only trunk, tags and the base bookmark immutable
    # heads (their ancestors are immutable too). The base is an immutable head whether it is a local bookmark or only
    # a remote one: bookmarks() finds the local, remote_bookmarks() the remote (checked on jj 0.47.1: it finds the
    # base on origin after the local bookmark is forgotten).
    # exact: because bookmarks("x") is a glob in 0.47.1, and a bare name errors while the bookmark does not exist
    # yet, which would fail the alias; exact: of a missing name is an empty set in both, and
    # remote_bookmarks(exact:"develop/1.1") does not match develop/1.1.x.
    # remote_bookmarks() has no remote argument: write_config is not given the remote's name, so it matches the base on
    # every remote except jj's @git copy, which jj excludes by default (jj help -k revsets; checked on jj 0.47.1 with
    # @git ahead of @origin), and a base on another remote being immutable is harmless.
    s = _revset_string(base_bookmark)
    alias = "present(trunk()) | tags() | bookmarks(exact:" + s + ") | remote_bookmarks(exact:" + s + ")"
    lines += ["", "[revset-aliases]", f'"immutable_heads()" = {_toml_string(alias)}']
    lines += ["", "[merge-tools.union]", 'program = "sh"', _UNION_MERGE_ARGS,
              "merge-tool-edits-conflict-markers = false", ""]
    return "\n".join(lines)


def write_config(path, *, user_name, user_email, base_bookmark, auto_track=()) -> bool:
    """Write config_text's text to path atomically; return False if the file already held this text."""
    path = Path(path)
    text = config_text(user_name=user_name, user_email=user_email, base_bookmark=base_bookmark, auto_track=auto_track)
    if path.is_file() and path.read_text() == text:
        return False
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "w") as handle:
            handle.write(text)
        os.replace(temp, path)
    except BaseException:
        os.unlink(temp)
        raise
    return True
