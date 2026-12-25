"""add_landing: each team's landing summary, read from the folder land itself keeps its records in."""
from functools import partial
from pathlib import Path

from dan.manifest.reader import landing_root
from dan.model.errors import ManifestError

from .read_landing import read_landing
from .read_running_batch import read_running_batch


def _landing(ports, manifest, running, now):
    """read_landing of land's folder for manifest, as the landing team derives it: worktree_root with ~
    expanded, else ~/devlop/team-<manifest stem>, then land; None when the manifest cannot be read."""
    path = Path(manifest)
    try:
        worktree_root = landing_root(ports.files.read_manifest(path), path.stem)
    except (OSError, ManifestError):
        return None
    root = Path(ports.files.expanduser(worktree_root))
    return read_landing(ports, root / "land", running, now)


def add_landing(ports, ctx, teams, ps, now) -> None:
    """Give each team row that loaded (it has a "root") a "landing" key when its land folder is a folder: read at
    most every 5 s per manifest, with running the wos of the integration batches the build queues' stage records
    show running now for that team: those keyed by its manifest stem plus those keyed None, which count for every
    team (read_running_batch; ps is read_ps's dict or None)."""
    running = read_running_batch(ports, [folder for _label, folder in ctx.queue_dirs()], ps)
    for team in teams:
        if "root" not in team:
            continue
        own = running.get(Path(team["manifest"]).stem, set()) | running.get(None, set())
        landing = ctx.cache.every(("landing", team["manifest"]), now, 5,
                                  partial(_landing, ports, team["manifest"], own, now))
        if landing is not None:
            team["landing"] = landing
