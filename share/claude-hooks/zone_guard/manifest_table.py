"""The team manifest as a table: the file manifest() names, parsed with tomllib.

idle_mode, charter and charter_seat read their keys from it. A manifest that cannot be read or parsed reads as
an empty table, so each caller answers as if its key were unset.
"""
import tomllib
from pathlib import Path

from zone_guard.manifest import manifest


def manifest_table() -> dict:
    """The parsed manifest; {} when it is missing, unreadable, unparsable, not UTF-8 or nested too deep. Never
    raises."""
    try:
        return tomllib.loads(Path(manifest()).read_text())
    # OSError: missing or unreadable; ValueError: tomllib.TOMLDecodeError and a non-UTF-8 file; RuntimeError:
    # RecursionError on a manifest nested too deep.
    except (OSError, ValueError, RuntimeError):
        return {}
