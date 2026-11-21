"""_state: whether a revision is clean or conflicted, for codeteam_jj._state."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _state(cwd, revision, config, run):
    word = host._log(cwd, revision, 'if(conflict, "conflicted", "clean") ++ "\\n"', config, run).strip()
    if word not in ("clean", "conflicted"):
        raise host.JjError(f"cannot read the state of {revision} from {word!r}")
    return word
