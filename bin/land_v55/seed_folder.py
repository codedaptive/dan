from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def _start(argv: list[str], **kwargs) -> object | None:
    """The started process, or None when it could not start."""
    try:
        return host.subprocess.Popen(argv, stdout=host.subprocess.DEVNULL, stderr=host.subprocess.DEVNULL,
                                     start_new_session=True, close_fds=True, **kwargs)
    except OSError:
        return None


def seed_folder(team: Team, folder: Path, wait: bool = True) -> None:
    """Start building each missing index in folder; best effort, never raises for a seed problem.

    A folder without an index leaves G7 and every index user there with nothing (S-59). Two seeds, each on its own:
    codeteam-seed-index copies a CodeGraph index in when .codegraph/codegraph.db is missing, and `ccting init` builds
    one when ccting's index file (.codegraph/tessera.db, `CCTING_DB`) is missing and ccting is installed. ccting gets
    stdin at EOF, so it skips its git-hook prompt and installs no hooks. Each seed runs in a new session with close_fds, so the child holds no lock
    file descriptor of the caller and never keeps its locks held. One that fails to start is skipped. With wait, it
    returns when every started seed has finished; without it, they carry on in the background.
    """
    if not team.c("seed_index", True):
        return
    index = folder / ".codegraph"
    seed = host.HERE / "codeteam-seed-index"
    procs = []
    if not (index / "codegraph.db").exists() and seed.exists():
        procs.append(_start([str(seed), str(folder)]))
    if not (index / host.CCTING_DB).exists() and host.shutil.which(host.CCTING):
        procs.append(_start([host.CCTING, "init", str(folder)], stdin=host.subprocess.DEVNULL))
    if wait:
        for proc in filter(None, procs):
            proc.wait()
