"""queue_dirs: the build queue folders the deck reads, each with its label."""
import os
from dan.manifest import reader
from pathlib import Path

from dan.team.constants import CT_HOME


def _repo(manifest):
    """The folder the manifest's top-level `repo` names, or None when the file cannot be read or has none. A lane
    table's own `repo` is not read: it names a lane's checkout, which no runner serves."""
    try:
        repo = reader.loads(Path(manifest).read_text()).get("repo")
    except (OSError, ValueError, RecursionError):
        return None
    return Path(repo).expanduser() if isinstance(repo, str) and repo else None


def _discovered(manifests, home):
    """home's run/queue, then <repo>/run/queue of each manifest whose repo names a folder not already listed. A runner
    serves run/queue in the checkout it runs for: production's in the codeteam checkout (home), codeteam-jj's in its
    manifest's repo. The deck already lists both manifests, so no home folder is written into the code. A folder
    with no runner is read too; read_queue leaves it out when it holds no job and has no live runner."""
    folders = [Path(home) / "run" / "queue"]
    seen = {folders[0].resolve()}
    for repo in filter(None, map(_repo, manifests)):
        folder = repo / "run" / "queue"
        if folder.resolve() not in seen:
            seen.add(folder.resolve())
            folders.append(folder)
    return folders


def queue_dirs(queue_dir, manifests, *, home=None):
    """[(label, folder)] of the build queue folders to read, in order. An explicit queue_dir (a path, or a list or
    tuple of paths) gives exactly those; else $CODETEAM_QUEUE_DIR (one path, or several joined by os.pathsep) gives
    exactly those; else run/queue under home (default CT_HOME) comes first, then each manifest's (_discovered). The
    label is the checkout the folder sits in: <checkout>/run/queue gives <checkout>'s name. A leading ~ in a given or
    $CODETEAM_QUEUE_DIR path is the user's home."""
    env = os.environ.get("CODETEAM_QUEUE_DIR")
    if queue_dir:
        given = queue_dir if isinstance(queue_dir, (list, tuple)) else [queue_dir]
        folders = [Path(p).expanduser() for p in given]
    elif env:
        folders = [Path(p).expanduser() for p in env.split(os.pathsep) if p]
    else:
        folders = _discovered(manifests, home or CT_HOME)
    return [(folder.parent.parent.name, folder) for folder in folders]
