"""The team manifest as a table: the file manifest() names, parsed with tomllib.

idle_mode, charter, designer_seat, docs_seat, workshop_refusal and integrator_session read their keys from it. A
manifest that cannot be read or parsed reads as an empty table, so each caller answers as if its key were unset.

jin_team and generated_write read the manifest themselves, not through this table. jin_team lets the RecursionError of
a manifest nested too deep reach the unreadable_input refusal in decide and mode_packages, where this table's {} would
answer False and let the write be judged as any other team's. generated_write's own read is a choice of structure, not a
guard: on a failed read _crosses raises and generated_write answers False, the same answer this table's {} would give
through an empty generated_key, and check_write then refuses the write unless the team's allow list lists it.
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
