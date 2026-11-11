"""jj steps for branch flow v5.5: the team's repository and its zone and request folders."""

from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import re
import subprocess
import tempfile


JJ = "/opt/homebrew/bin/jj"
MIN_VERSION = (0, 47, 1)
# Every call passes this so a command that would open an editor fails instead of
# waiting on a terminal nobody watches. The value is a TOML string: jj 0.47.1 refuses
# a bare false, which TOML reads as a boolean.
NO_EDITOR = ("--config", 'ui.editor="false"')
LOCK_NAME = "codeteam-folder-add.lock"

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


def _add_folder(repo, cwd, folder, name, zone, paths, config, run, lock):
    repo = Path(repo)
    if not paths:
        raise ValueError("a folder needs at least one sparse path")
    if not (repo / ".jj").is_dir():
        raise JjError(f"no jj repository at {repo}")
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
