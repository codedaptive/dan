"""_conflict_lines: each conflicted path of a commit with jj's description of its conflict, for
codeteam_jj._conflict_lines."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _conflict_lines(cwd, revision, config, run):
    lines = []
    for line in host._jj(["resolve", "--list", "-r", revision], cwd, config, run).stdout.splitlines():
        if not line.strip():
            continue
        match = host._CONFLICT_DESCRIBED.match(line)
        if not match:
            raise host.JjError(f"cannot read jj resolve --list line {line!r}")
        lines.append((match.group(1), match.group(2).strip()))
    return lines
