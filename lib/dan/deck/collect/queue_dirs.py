"""queue_dirs: the build queue folders the deck reads, each with its label."""
import os
from pathlib import Path

from dan.paths.env_name import env_name
from dan.team.constants import CT_HOME

from ..expand_user import expand_user


def _repo(ports, manifest):
    try:
        repo = ports.files.read_manifest(manifest).get("repo")
    except (OSError, ValueError, RuntimeError):
        return None
    return expand_user(ports.files, repo) if isinstance(repo, str) and repo and "\0" not in repo else None


def _expanded(ports, paths):
    return [expand_user(ports.files, p) for p in paths if "\0" not in str(p)]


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
    env = ports.environ.get(env_name("CODETEAM_QUEUE_DIR"))
    if queue_dir:
        given = queue_dir if isinstance(queue_dir, (list, tuple)) else [queue_dir]
        folders = _expanded(ports, given)
    elif env:
        folders = _expanded(ports, filter(None, env.split(os.pathsep)))
    else:
        folders = _discovered(ports, manifests, home or CT_HOME)
    return [(folder.parent.parent.name, folder) for folder in folders]
