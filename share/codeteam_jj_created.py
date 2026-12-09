"""_created: the ID of the commit a `new --no-edit` run reports making, read from its output (_CREATED), for
codeteam_jj._created."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _created(result):
    match = host._CREATED.search(result.stderr) or host._CREATED.search(result.stdout)
    if not match:
        # No ID means no safe abandon: a guessed revset could hit another commit. The output names it instead.
        output = result.stderr.strip() or result.stdout.strip()
        raise host.JjError(f"cannot read the new commit from the output; it was left in place: {output!r}")
    return match.group(1)
