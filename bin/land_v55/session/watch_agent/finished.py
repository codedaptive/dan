host: object  # set by bin/watch-agent before this file runs: its globals, read at call time


def finished(rec):
    """A completed agent's last record carries stop_reason: end_turn."""
    if not rec:
        return False
    m = rec.get("message") or {}
    return m.get("stop_reason") == "end_turn"
