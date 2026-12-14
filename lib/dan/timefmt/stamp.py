"""The timestamp spellings in Dan's records, messages and filenames."""
from __future__ import annotations

from datetime import datetime, timezone, tzinfo
from enum import Enum

from dan.model.errors import ClockError


class Stamp(Enum):
    # Pattern and UTC flag. None selects local ISO seconds or UTC ISO auto precision.
    LOCAL = None, False
    NAIVE = "%Y-%m-%dT%H:%M:%S", False
    LEDGER = "%Y-%m-%dT%H:%M", False
    DATE = "%Y-%m-%d", False
    LOG = "%Y-%m-%d %H:%M:%S", False
    MESSAGE = "%Y-%m-%d %H:%M", False
    IDLE = "%m-%d %H:%M", False
    TICKET = "%Y%m%d-%H%M%S", False
    SNAPSHOT = "%m%d%H%M%S", False
    MINUTE = "%H:%M", False
    SECOND = "%H:%M:%S", False
    UTC = "%Y-%m-%dT%H:%M:%SZ", True
    PATCH = "%Y%m%dT%H%M%SZ", True
    RUN = "%Y-%m-%dT%H:%M:%S+00:00", True
    METRICS = None, True


def stamp(at: float, style: Stamp = Stamp.LOCAL, *, zone: tzinfo | None = None) -> str:
    """Format a supplied instant in UTC or the requested zone (host local by default)."""
    pattern, utc = style.value
    try:
        moment = datetime.fromtimestamp(at, timezone.utc)
        if not utc:
            moment = moment.astimezone(zone)
        if pattern:
            return moment.strftime(pattern)
        return moment.isoformat(timespec="auto" if utc else "seconds")
    except (ValueError, OSError, OverflowError) as error:
        raise ClockError(str(error)) from error
