"""jj steps for branch flow v5.5: the team's repository, its zone and request folders, joins, squashes and their review."""

from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import quote


JJ = "/opt/homebrew/bin/jj"
MIN_VERSION = (0, 47, 1)
# Every call passes this so a command that would open an editor fails instead of
# waiting on a terminal nobody watches. The value is a TOML string: jj 0.47.1 refuses
# a bare false, which TOML reads as a boolean.
NO_EDITOR = ("--config", 'ui.editor="false"')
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


def _jj(args, cwd, config, run):
    """Run one jj command; every jj call in this module goes through here."""
    config = Path(config)
    if not config.is_file():
        raise JjError(f"no jj config at {config}")
    # jj settings live only in the team's config file, which JJ_CONFIG points to;
    # `jj config set` writes under ~/.config/jj, so no call uses it (R-27, docs/RULINGS.md).
    env = {**os.environ, "JJ_CONFIG": str(config)}
    try:
        result = (run or subprocess.run)([JJ, *NO_EDITOR, *args], cwd=str(cwd), env=env,
                                         capture_output=True, text=True, stdin=subprocess.DEVNULL)
    except FileNotFoundError as error:
        # subprocess raises the same error for a missing cwd as for a missing jj.
        if not Path(cwd).is_dir():
            raise JjError(f"no folder at {cwd}") from error
        raise JjError(f"{JJ} not found") from error
    if result.returncode:
        raise JjError(f"jj {' '.join(args[:2])} exited {result.returncode}: {result.stderr.strip()}")
    return result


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


def remove_folder(cwd, name, *, config, run=None) -> None:
    """Remove the named workspace, deleting its folder and git worktree; jj needs the name (trial 1, S4)."""
    if not name:
        raise ValueError("a folder name is required")
    require_version(cwd, config=config, run=run)
    _jj(["workspace", "remove", name], cwd, config, run)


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


def _zone_file(repo, prefix, zone, suffix=""):
    # Quoted so a zone name holding "/" stays one file in .jj.
    return Path(repo) / ".jj" / f"{prefix}{quote(zone, safe='')}{suffix}"


@contextmanager
def zit_lock(repo, zone, *, lock=None):
    """Hold the zone's ZIT lock: join and squash take it, so they never overlap each other, and wait while the coordinator holds it for the zone's ZITs (SPEC v5.5 §5.1, §6.2)."""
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


def _refuse_squash_out(state, zone_folder, origin, zone, config, run):
    # One squash out per zone at a time (settled S-2): the last one is out while it exists and origin lacks it.
    previous = state.read_text().strip() if state.is_file() else ""
    if previous and _log(zone_folder, f"present({previous}) ~ ::{origin}", 'change_id ++ "\\n"', config, run).strip():
        raise JjError(f"zone {zone} already has a squash out: {previous}")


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
    """Squash the zone's changes since origin into one new commit on origin and put the zone on it (SPEC v5.5 §7.1)."""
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
        squash_id = _make_squash(zone_folder, origin, zone, message, config, run)
        line = _log(zone_folder, squash_id,
                    'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"',
                    config, run)
        fields = line.split()
        if len(fields) != 3 or fields[2] not in ("conflicted", "clean"):
            # jj squash has already moved the zone's changes into squash_id and the zone bookmark back to origin
            # (jj-trial-2.log S8), so the error names the commit that now holds them.
            raise JjError(f"cannot read the squash from {line!r}; the zone's changes were left in {squash_id}")
        # The full change ID: a short one can become ambiguous as the repository grows.
        state.write_text(fields[0] + "\n")
        # The S-2 record is written before the zone moves onto the squash, so no failure after it can leave the
        # zone on an unrecorded squash; bookmark set and new do not rewrite the squash, so the IDs read above stay valid.
        _jj(["bookmark", "set", zone, "-r", squash_id], zone_folder, config, run)
        _jj(["new", squash_id], zone_folder, config, run)
        return Squash(fields[0], fields[1], fields[2] == "conflicted")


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


def _toml_string(value):
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + re.sub(r"[\x00-\x1f\x7f]", lambda m: f"\\u{ord(m.group()):04x}", escaped) + '"'


def write_config(path, *, user_name, user_email, auto_track=()) -> bool:
    """Write the team's jj config at path; return False if it already held this text."""
    path = Path(path)
    lines = ["[user]", f"name = {_toml_string(user_name)}", f"email = {_toml_string(user_email)}", "",
             "[snapshot]", "auto-update-stale = true"]
    if auto_track:
        fileset = " | ".join('glob:"' + glob.replace("\\", "\\\\").replace('"', '\\"') + '"' for glob in auto_track)
        lines.append(f"auto-track = {_toml_string(fileset)}")
    lines += ["", "[merge-tools.union]", 'program = "sh"', _UNION_MERGE_ARGS,
              "merge-tool-edits-conflict-markers = false", ""]
    text = "\n".join(lines)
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
