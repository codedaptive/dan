"""Whether a work order sent back by a landing conflict still waits for the next promote."""
from collections.abc import Callable
from pathlib import Path


def bounce_waits(land_dir: Path, wo: str, last: float, lab: bool, promoted: Callable[[], float]) -> bool:
    """True when wo was sent back by a landing conflict (<wo>.bounce.txt) at or after `last` and no promote is
    recorded since. The landing tool told it to wait for the landed work to be promoted, so it is not judged until a
    promote is recorded after the bounce (Orc-Moot #3999, D363); after that promote, a lane that does not act is
    reported as before. A lab never promotes: there the landing tool tells it to merge the base at once, so it is
    judged as any other (D468). promoted() gives the newest promote's time; it is called only when the bounce counts.
    """
    try:
        bounced = Path(land_dir, "wo", f"{wo}.bounce.txt").stat().st_mtime
    except OSError:
        return False
    return bounced >= last and not lab and promoted() < bounced
