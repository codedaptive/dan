"""Retry a failed join only after one of its inputs moves."""


def known_failure(rec: dict, head: str, zone_tip: str) -> bool:
    """Report a previous join failure at the same request and zone commits."""
    failure = rec["known_failure"]
    if failure["head"] != head or failure["zone_tip"] != zone_tip:
        return False
    print(f"kept {rec['wo']}: join exit {failure['exit']} at HEAD {head} on zone tip {zone_tip}; "
          "unchanged since, not retried")
    return True
