"""queue_dirs: the build queue folders the deck reads, each with its label."""
import os
from pathlib import Path

from dan.paths.env_name import env_name
from dan.team.constants import CT_HOME


def _repo(ports, manifest):
    """The folder the manifest's top-level `repo` names, or None when the file cannot be read or has none. A lane
    table's own `repo` is not read: it names a lane's checkout, which no runner serves."""
    try:
        repo = ports.files.read_manifest(manifest).get("repo")
    except (OSError, ValueError, RuntimeError):
        return None
    return ports.expand(Path(repo)) if isinstance(repo, str) and repo else None


def _discovered(ports, manifests, home):
    """home's run/queue, then <repo>/run/queue of each manifest whose repo names a folder not already listed. A runner
    serves run/queue in the checkout it runs for: production's in the codeteam checkout (home), codeteam-jj's in its
    manifest's repo. The deck already lists both manifests, so no home folder is written into the code. A folder
    with no runner is read too; read_queue leaves it out when it holds no job and has no live runner."""
    folders = [Path(home) / "run" / "queue"]
    seen = {ports.files.resolve(folders[0])}
    for repo in filter(None, (_repo(ports, m) for m in manifests)):
        folder = repo / "run" / "queue"
        if ports.files.resolve(folder) not in seen:
            seen.add(ports.files.resolve(folder))
            folders.append(folder)
    return folders


def queue_dirs(ports, queue_dir, manifests, *, home=None):
    """[(label, folder)] of the build queue folders to read, in order. An explicit queue_dir (a path, or a list or
    tuple of paths) gives exactly those; else $CCDAN_QUEUE_DIR (one path, or several joined by os.pathsep) gives
    exactly those; else run/queue under home (default CT_HOME) comes first, then each manifest's (_discovered). The
    label is the checkout the folder sits in: <checkout>/run/queue gives <checkout>'s name. A leading ~ in a given or
    $CCDAN_QUEUE_DIR path is the user's home."""
    env = ports.environ.get(env_name("CODETEAM_QUEUE_DIR"))
    if queue_dir:
        given = queue_dir if isinstance(queue_dir, (list, tuple)) else [queue_dir]
        folders = [ports.expand(Path(p)) for p in given]
    elif env:
        folders = [ports.expand(Path(p)) for p in env.split(os.pathsep) if p]
    else:
        folders = _discovered(ports, manifests, home or CT_HOME)
    return [(folder.parent.parent.name, folder) for folder in folders]
