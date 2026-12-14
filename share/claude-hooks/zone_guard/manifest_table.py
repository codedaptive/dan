"""The team manifest as a table: the file manifest() names, parsed with tomllib.

idle_mode, charter, designer_seat, docs_seat, workshop_refusal and integrator_session read their keys from it. A
manifest that cannot be read or parsed reads as an empty table, so each caller answers as if its key were unset.

jin_team and generated_write let deeply nested input raise. Only generated_write caches the result.
"""
from dan.manifest import reader
from pathlib import Path

from zone_guard import state
from zone_guard.manifest import manifest


def manifest_table() -> dict:
    """The parsed manifest; {} when it is missing, unreadable, unparsable, not UTF-8 or nested too deep. Never
    raises."""
    try:
        return reader.loads(Path(manifest()).read_text())
    # OSError: missing or unreadable; ValueError: reader.TOMLDecodeError and a non-UTF-8 file; RuntimeError:
    # RecursionError on a manifest nested too deep.
    except (OSError, ValueError, RuntimeError):
        return {}


def cached_manifest() -> dict:
    """The parsed manifest (zone_guard.manifest names it), read on first use; {} when it cannot be read or parsed,
    which every reader takes as a team with no [land] settings."""
    if state._MANIFEST is None:
        try:
            with open(manifest(), "rb") as f:
                state._MANIFEST = reader.loads(f.read())
        except (OSError, reader.TOMLDecodeError, UnicodeDecodeError):
            state._MANIFEST = {}
    return state._MANIFEST
