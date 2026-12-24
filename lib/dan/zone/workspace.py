"""Workspace manifests, generated files and Cargo package locations (D486, Orc-Tessera #4362).

Reach (bin/codeteam-land) turns a Cargo.lock change into the crates it changes; the lock names packages, and this
map gives each name its folder. Build output (target), node_modules and dot folders hold no workspace packages and
are not walked.
"""
import tomllib
from collections.abc import Mapping
from os import fspath
from pathlib import Path


_SKIPPED = {"target", "node_modules"}


def cargo_package_folders(workspace: Path, *, walk, is_file, read) -> dict[str, str | tuple[str, ...]] | None:
    """Map each Cargo.toml [package] name to its relative POSIX folder ("." for the root) or a sorted tuple
    of all its folders when declared in more than one. Skip unparsable manifests. Return None when `workspace`
    has no Cargo.toml of its own."""
    if not is_file(workspace / "Cargo.toml"):
        return None
    folders: dict[str, list[str]] = {}
    for root, dirs, files in walk(workspace):
        dirs[:] = [d for d in dirs if d not in _SKIPPED and not d.startswith(".")]
        if "Cargo.toml" not in files:
            continue
        try:
            name = tomllib.loads(read(Path(root) / "Cargo.toml")).get("package", {}).get("name")
        except tomllib.TOMLDecodeError:
            continue
        if name is not None:
            folders.setdefault(name, []).append(Path(root).relative_to(workspace).as_posix())
    return {name: paths[0] if len(paths) == 1 else tuple(sorted(paths)) for name, paths in folders.items()}


def generated_key(manifest, *, files) -> dict[str, tuple[str, ...]]:
    """{generated glob: (input glob, ...)} from `[land] generated` of manifest (a TOML path, read with ~ expanded,
    or a parsed mapping)."""
    if not isinstance(manifest, Mapping):
        try:
            manifest = files.read_manifest(files.expanduser(fspath(manifest)), binary=True)
        except (TypeError, OSError, ValueError):   # ValueError: bad TOML, or bytes that are not UTF-8
            return {}
    land = manifest.get("land")
    table = land.get("generated") if isinstance(land, Mapping) else None
    if not isinstance(table, Mapping):
        return {}
    return {str(gen): tuple(str(i) for i in inputs) for gen, inputs in table.items() if isinstance(inputs, list)}
