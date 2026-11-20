"""The plugin's internal `wake-run`: the detached launch that the wake key starts."""


def wake_run(a) -> None:
    """Launch a.rest = [manifest, agent] and show launch's output as a herdr notice.

    No time limit: up_start waits behind each other session's start, each wait bounded by
    START_STAGGER_S and by the halt check, but the number of holders is other sessions' starts
    (the loop's among them), which nobody here can count. A timeout would kill launch mid-wait
    and the session would never start.
    """
    from .plugin import ct2, notify  # plugin imports this module for its COMMANDS
    if len(a.rest) != 2:  # launch takes any number of targets, so the count is checked here
        raise ValueError(f"wake-run takes a manifest and an agent, got {a.rest!r}")
    r = ct2("launch", *a.rest, capture=True, timeout=None)
    notify("codeteam launch", ((r.stdout or r.stderr).strip() or "done")[-300:])
