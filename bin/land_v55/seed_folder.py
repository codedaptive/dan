from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def seed_folder(team: Team, folder: Path, wait: bool = True) -> None:
    """Start copying a CodeGraph index into folder when it has none; best effort, never raises for a seed problem.

    A jj folder without an index leaves G7 and every CodeGraph user there with nothing (S-59). The seed runs in a new
    session with close_fds, so the child holds no lock file descriptor of the caller and never keeps its locks held.
    With wait, it waits up to seed_wait_s; a seed still running then carries on in the background, not an error (as
    wo_cut_git does).
    """
    if not team.c("seed_index", True):
        return
    if (folder / ".codegraph" / "codegraph.db").exists():
        return
    seed = host.HERE / "codeteam-seed-index"
    if not seed.exists():
        return
    try:
        proc = host.subprocess.Popen([str(seed), str(folder)], stdout=host.subprocess.DEVNULL,
                                     stderr=host.subprocess.DEVNULL, start_new_session=True, close_fds=True)
    except OSError:
        return
    if not wait:
        return
    try:
        proc.wait(timeout=float(team.c("seed_wait_s", 20)))
    except host.subprocess.TimeoutExpired:
        pass
