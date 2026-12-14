"""generated_key: the manifest's `[land] generated` table, the generated files a lane may carry past its walls.

Each entry maps a generated glob to the input globs it is built from (SPEC v5.5 §18). Empty means nothing crosses,
which is the closed answer, so every way of not having the table (no key, no [land], a manifest of None, a missing or
unreadable file, bad TOML, bytes that are not UTF-8, a value that is not a table) gives {}; an entry whose value is
not a list is skipped.
A caller that already holds the parsed manifest passes the mapping, so the file is not read twice.
Stdlib only.
"""
import os
from dan.manifest import reader
from collections.abc import Mapping


def generated_key(manifest: str | os.PathLike | Mapping | None) -> dict[str, tuple[str, ...]]:
    """{generated glob: (input glob, ...)} from `[land] generated` of manifest (a TOML path, read with ~ expanded,
    or a parsed mapping)."""
    if not isinstance(manifest, Mapping):
        try:
            with open(os.path.expanduser(manifest), "rb") as f:
                manifest = reader.loads(f.read())
        except (TypeError, OSError, ValueError):   # ValueError: bad TOML, or bytes that are not UTF-8
            return {}
    land = manifest.get("land")
    table = land.get("generated") if isinstance(land, Mapping) else None
    if not isinstance(table, Mapping):
        return {}
    return {str(gen): tuple(str(i) for i in inputs) for gen, inputs in table.items() if isinstance(inputs, list)}
