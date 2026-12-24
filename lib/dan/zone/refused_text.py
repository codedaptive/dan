from dan.zone.constants import REFUSED_PREFIX


def refused_text(reason: str) -> str:
    return f"{REFUSED_PREFIX} {reason}"
