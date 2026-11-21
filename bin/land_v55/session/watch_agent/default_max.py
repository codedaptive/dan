host: object  # set by bin/watch-agent before this file runs: its globals, read at call time


def default_max():
    """Seconds --max blocks by default: the session's Bash limit less a minute (codeteam sets 30 minutes since
    2026-11-02), at least 30; 540 s, under Claude Code's old 10-minute ceiling, when no limit is set (Bob,
    2026-11-05: fewer re-waits, and each re-wait is a turn that re-reads the waiting agent's context)."""
    try:
        return max(30, int(host.os.environ["BASH_DEFAULT_TIMEOUT_MS"]) // 1000 - 60)
    except (KeyError, ValueError):
        return 540
