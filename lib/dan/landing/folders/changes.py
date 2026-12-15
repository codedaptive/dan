from __future__ import annotations

import datetime as dt
from os import fsdecode
from pathlib import Path

from dan.landing.shared.commands import git
from dan.model.files import record_text
from dan.paths.sparse import in_sparse
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def save_unsaved_diff(ports: LandingPorts, team: Team, rec: dict) -> Path:
    """Write a request folder's unsaved work inside its sparse paths to <land dir>/discarded/<wo>-<UTC time>.diff and
    return that path: its tracked changes against HEAD, staged and unstaged, then a new-file patch for each untracked
    file git does not ignore. Patches are binary (--binary), so the diff is read and written as bytes; `git apply`
    restores its content, as unstaged changes, in a folder at the same HEAD. Written to a .tmp file and moved into
    place, so the diff is whole or absent."""
    tree = Path(rec["tree"])
    paths = rec.get("paths") or ["."]
    patch = _git(ports, tree, "diff", "--binary", "HEAD", "--", *paths)
    untracked = _git(ports, tree, "ls-files", "--others", "--exclude-standard", "-z", "--", *paths)
    for name in filter(None, untracked.split(b"\0")):
        # --no-index exits 1 when the files differ, which a new file always does against /dev/null.
        patch += _git(ports, tree, "diff", "--binary", "--no-index", "--", "/dev/null", fsdecode(name), ok=(0, 1))
    stamp = dt.datetime.fromtimestamp(ports.clock.now(), dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = team.dir / "discarded" / f"{rec['wo']}-{stamp}.diff"
    ports.files.ensure_folder(path.parent)
    tmp = path.with_name(f"{path.name}.tmp")
    ports.files.write(tmp, patch)
    ports.files.move_atomic(tmp, path)
    return path


def _git(ports: LandingPorts, tree, *args: str, ok: tuple[int, ...] = (0,)) -> bytes:
    """git's stdout as bytes, run in tree; raises CalledProcessError on an exit code not in ok."""
    argv = ["git", "-C", str(tree), *args]
    run = ports.proc.run(argv, stdin=None)
    if run.returncode not in ok:
        raise ports.command_error(run.returncode, argv, run.stdout, run.stderr)
    return run.stdout


def uncommitted(ports: LandingPorts, rec: dict, *, except_records: bool = False) -> str:
    """The `git status --porcelain` lines of a request folder's uncommitted changes inside its sparse paths; "" when it
    has none or the folder is gone. A new file never added is work too; with except_records (join and remove_joined
    for a team without ccjin, finish_ended_folders, remove_finished_v54_trees) a test record the zone tool wrote at
    the folder's root (an untracked root-level `.test-record*`) is not; without it (folder-remove, and join and
    remove_joined for a team that runs ccjin) such a record inside the request's paths still counts, so its folder
    stays. Git sees every file outside the sparse paths as deleted, so only changes inside them count; both status
    columns count. Paths are read NUL-separated, so they are compared unquoted, and a rename's line shows
    "<from> -> <to>". Unstripped: a line starts with its two status columns."""
    tree = Path(rec["tree"])
    if not ports.files.is_dir(tree):
        return ""
    return "\n".join(f"{xy} {' -> '.join(reversed(paths))}" for xy, paths in _status(ports, tree)
                     if in_sparse(paths[0], rec.get("paths") or ["."])
                     and not (except_records and _test_record(xy, paths[0])))


def _test_record(xy: str, path: str) -> bool:
    """Whether a status entry is an untracked test record at the folder's root."""
    return xy == "??" and path.startswith(".test-record") and "/" not in path


def _status(ports: LandingPorts, tree) -> list[tuple[str, list[str]]]:
    """Each `git status --porcelain -z` entry as its two status columns and its paths, the destination first: a
    rename or copy carries its source path in the next field."""
    fields = git(ports, tree, "status", "--porcelain", "-z", "--untracked-files=normal").stdout.split("\0")
    entries, i = [], 0
    while fields[i]:
        n = 2 if "R" in fields[i][:2] or "C" in fields[i][:2] else 1
        entries.append((fields[i][:2], [fields[i][3:], *fields[i + 1:i + n]]))
        i += n
    return entries


def own_work_tree(ports: LandingPorts, tree: Path) -> bool:
    """Whether git reads tree as its own work tree. A kept folder whose git link is gone is not one: there git
    reports a parent repository's status, or none, so its changes cannot be checked."""
    top = git(ports, tree, "rev-parse", "--show-toplevel", check=False)
    return not top.returncode and ports.files.resolve(Path(top.stdout.strip())) == ports.files.resolve(tree)


def live_cwd_pid(ports: LandingPorts, tree: Path) -> int | None:
    """The pid of the first process lsof lists, other than this one, whose working directory is tree or a folder
    inside it; None when there is none. It sees only processes running at the moment it reads: a lead with
    no command running in the folder then is not seen, since its session keeps its own working directory. An OSError (no lsof) or subprocess.TimeoutExpired is raised to the
    caller."""
    root = ports.files.resolve(tree).parts
    listed = ports.proc.run(["lsof", "-a", "-d", "cwd", "-F", "pn"], stdin=None, timeout=120)
    pid = None
    for line in record_text(listed.stdout, "strict").splitlines():
        if line.startswith("p"):
            pid = int(line[1:])
        elif line.startswith("n") and pid != ports.pid \
                and Path(line[1:]).parts[:len(root)] == root:
            return pid
    return None
