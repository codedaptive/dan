"""Output policy for landing runners."""
import sys


def line_buffered_stdout() -> None:
    """Flush each runner line under launchd, tolerating streams without reconfigure."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
