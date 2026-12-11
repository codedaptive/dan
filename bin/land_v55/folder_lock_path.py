from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def folder_lock_path(team: Team) -> Path:
    """The library's folder lock, in the repository's .git; when the repository is itself a worktree (its .git is a
    file), in the common git folder git names for it; when git names none, at <repo>/.git/<lock> as for a
    repository, which fails there since .git is a file."""
    state = team.repo / host.codeteam_jj.STATE_FOLDER["ccwuji"]
    if state.is_file():
        # A worktree's .git is a file, so a lock under it fails with NotADirectoryError.
        common = host.git(team.repo, "rev-parse", "--path-format=absolute", "--git-common-dir",
                          check=False).stdout.strip()
        if common:
            return host.Path(common) / host.codeteam_jj.LOCK_NAME
    return state / host.codeteam_jj.LOCK_NAME
