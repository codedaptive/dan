"""The seconds of --wait."""


def wait_seconds(text, *, ports):
    """The seconds of --wait. `auto` is the caller's shell limit (BASH_DEFAULT_TIMEOUT_MS) less a minute, at
    least 30 s, so a wait that has not ended returns its WAITING line before the shell kills it; with no limit
    known, 100 s, under Claude Code's default shell limit of 120 s."""
    if text != "auto":
        return float(text)
    try:
        return max(30.0, float(ports.env["BASH_DEFAULT_TIMEOUT_MS"]) / 1000 - 60)
    except (KeyError, ValueError):
        return 100.0
