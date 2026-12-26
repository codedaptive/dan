import sys


def sync_warning(wo: str, result) -> bool:
    """Print one stderr line when the zone folder sync after the join failed (its lines joined by "; "); say so."""
    warning = getattr(result, "warning", None)
    if not warning:
        return False
    detail = "; ".join(line.strip() for line in warning.splitlines() if line.strip())
    print(f"{wo}: zone folder sync failed: {detail}", file=sys.stderr)
    return True
