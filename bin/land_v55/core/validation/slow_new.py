# slow_new: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def slow_new(rows, prev_rows, reported, changed, seen=frozenset()):
    """The sites new to the code (Orc-Moot #3929, 2026-11-12): over the line now, and either in a file the work landed
    since the last survey changed and never over the line in any survey before, or over the line in two surveys
    running and never reported. A run type-checks only what it rebuilds, so a site can be missing from one survey and
    back in the next with the same time (moot: ConvergenceKit's hpkeMalformedAndCrossRoleInputsReject, 869 ms both
    times, Orc-Moot #3930); that is not new code. changed: the files changed since the last survey, or None when that
    is not known. seen: every site over the line in any survey so far."""
    prev = {slow_site(*r[:3]) for r in prev_rows}
    new = []
    for r in rows:
        site = slow_site(*r[:3])
        if changed is not None and r[0] in changed:
            fresh = site not in prev and site not in seen
        else:
            fresh = site in prev and site not in reported
        if fresh:
            new.append(r)
    return new
