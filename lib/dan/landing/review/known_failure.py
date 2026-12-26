"""Retry a failed check or join only after one of its inputs moves or its coordinator retries it."""


def known_failure(rec: dict, head: str, zone_tip: str, tool: str | None) -> bool:
    """Report a previous check or join failure at the same request commit, zone commit and tool version. False when
    it was retried by hand since, or the tool version cannot be read."""
    failure = rec["known_failure"]
    if "retried" in failure or tool is None:
        return False
    if (head, zone_tip, tool) != (failure["head"], failure["zone_tip"], failure.get("tool")):
        return False
    print(f"kept {rec['wo']}: {failure['step']} exit {failure['exit']} at HEAD {head} on zone tip {zone_tip} "
          f"under {tool}; unchanged since, not retried")
    return True
