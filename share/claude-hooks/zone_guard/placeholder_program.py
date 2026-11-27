from zone_guard import state


def _refuse(filler):
    """Refuses `filler` as check_command_word refuses a command word the shell rewrites, with state.REFEED held at 0
    for the call so its re-feed exemption does not apply; the refusal names `filler` as the token."""
    from zone_guard.check_command_word import check_command_word   # here: it imports inner_git, which imports this
    held, state.REFEED = state.REFEED, 0
    try:
        check_command_word(filler)
    finally:
        state.REFEED = held


def placeholder_program(rest, filler):
    """Refuses a re-feed segment whose command word is the placeholder `filler` (inner_git's INPUT), `rest` being the
    words after it, unless each of them is `filler` too: a segment that is only `{}` (`'echo a; {}'`), or the
    filler inner_git appends, put at a segment start by a `)` of prose. The runner's `:::` words or stdin supply the
    program, and may supply a whole command line (`parallel '{} -D' ::: 'git branch zone/x'` deletes zone/x), so no
    word after the placeholder can be judged. The refusal is check_command_word's (_refuse)."""
    if any(w != filler for w in rest):
        _refuse(filler)
