from dan.zone.constants import REFUSED_PREFIX


def refused_reason(lines: list[str]) -> str | None:
    return next((line.rstrip() for line in lines if line.startswith(REFUSED_PREFIX)), None)
