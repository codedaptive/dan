"""_zone_file: a zone's own file in the state folder (its ZIT lock, squash record or commit record), for
codeteam_jj._zone_file. In a git worktree, whose `.git` is a file, that folder is the main repository's common git
folder, so every worktree of one repository shares the same files."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _zone_file(repo, prefix, zone, suffix=""):
    # Quoted so a zone name holding "/" stays one file in the state folder.
    return _state_folder(repo) / f"{prefix}{host.quote(zone, safe='')}{suffix}"


def _state_folder(repo):
    state = host.Path(repo) / host.STATE_FOLDER[host.history()]
    if not state.is_file():
        return state
    # Not host._git: it needs a team jj config, which rev-parse never reads and which would make the lock path depend
    # on the caller's environment, so two processes on one repository could pick different lock files.
    try:
        result = host.subprocess.run([host.GIT, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                     cwd=str(repo), capture_output=True, text=True, stdin=host.subprocess.DEVNULL)
    except OSError:
        return state
    # A failing git keeps `<repo>/.git`, so callers that only build the path never start raising.
    common = result.stdout.strip() if result.returncode == 0 else ""
    return host.Path(common) if common else state
