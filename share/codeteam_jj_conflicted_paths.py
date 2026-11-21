"""_conflicted_paths: the paths `jj resolve --list` names conflicted in a commit, for codeteam_jj._conflicted_paths."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _conflicted_paths(cwd, revision, config, run):
    # Called only on a commit known to conflict: on a clean one jj exits 2 (jj-trial-2.log:262-264).
    paths = []
    for line in host._jj(["resolve", "--list", "-r", revision], cwd, config, run).stdout.splitlines():
        if not line.strip():
            continue
        match = host._CONFLICT_LINE.match(line)
        if not match:
            raise host.JjError(f"cannot read jj resolve --list line {line!r}")
        paths.append(match.group(1))
    return tuple(paths)
