"""_created: the commit `jj new --no-edit` made, read from its output, for codeteam_jj._created."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _created(result):
    match = host._CREATED.search(result.stderr) or host._CREATED.search(result.stdout)
    if not match:
        # No ID means no safe abandon: a guessed revset could hit another commit. jj's output names it instead.
        output = result.stderr.strip() or result.stdout.strip()
        raise host.JjError(f"cannot read the new commit from jj new; it was left in place: {output!r}")
    return match.group(1)
