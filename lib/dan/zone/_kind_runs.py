"""Keep pytest from collecting other groups in test-one folder runs that name no kind."""
import os
from pathlib import Path

from dan.paths.is_test_name import is_test_name
from dan.zone.plan import TEST_ONE_SKIP_DIRS
from dan.zone.storage import is_dir, is_file, walk


def _kind(folder: str, *, ports) -> str | None:
    """The kind a folder's files are (folder_kind: the deepest named folder wins)."""
    return ports.rules.folder_kind(f"{folder}/x")


def _owners(root: Path, rel: str, *, ports) -> tuple[dict[str, str | None], dict[str | None, list[str]]]:
    """The region roots below rel (folders whose kind differs from their parent's), each with its kind, and the
    Python test files by the deepest region root holding them (None: under no root, an unnamed file)."""
    roots, files = {}, {}
    for here, dirs, names in walk(root / rel, ports=ports):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in TEST_ONE_SKIP_DIRS)
        folder = os.path.normpath(os.path.join(rel, os.path.relpath(here, root / rel)))
        if folder != rel and _kind(folder, ports=ports) != _kind(os.path.dirname(folder), ports=ports):
            roots[folder] = _kind(folder, ports=ports)
        owner = next((r for r in reversed(roots) if folder == r or _under(folder, r)), None)
        files.setdefault(owner, []).extend(os.path.join(folder, n) for n in names if is_test_name(n))
    return roots, files


def _under(path: str, folder: str) -> bool:
    return path.startswith(folder + "/")


def _folder_legs(root: Path, rel: str, group: str, *, ports) \
        -> tuple[list[tuple[str, str]], list[tuple[str, str]], list[str]]:
    """The legs, skipped files and pytest words for one folder run whose own kind is None."""
    roots, files = _owners(root, os.path.normpath(rel), ports=ports)
    own = [r for r, k in roots.items() if k == group]
    other = {r: k for r, k in roots.items() if k not in (None, group)}
    skipped = [(f, k) for r, k in other.items() for f in files.get(r, [])]
    legs = sorted(r for r in own if files.get(r))
    if group != "unit" and files.get(None) and legs:
        return [("py", rel)] + [("py", g) for g in legs], skipped, [f"--ignore={d}" for d in sorted(roots)]
    kept = any(not any(_under(f, d) for d in other) for found in files.values() for f in found)
    nested = [("py", g) for g in legs if any(_under(g, d) for d in other)]
    return ([("py", rel)] if kept else []) + nested, skipped, [f"--ignore={d}" for d in sorted(other)]


def _kind_runs(runs: list[tuple[str, str]], root: Path, group: str, *, skip_files: bool, ports) \
        -> tuple[list[tuple[str, str]], list[tuple[str, str]], list[str]]:
    """Return runs, skipped (file, kind) pairs and shared pytest words.
    Filter unnamed pytest folders by group and individually named files only with skip_files."""
    out, skipped, words = [], [], []
    for kind, rel in runs:
        if kind != "py":
            out.append((kind, rel))
            continue
        if skip_files and rel.endswith(".py") and is_file(root / rel, ports=ports):
            file_kind = ports.rules.folder_kind(os.path.normpath(rel))
            if file_kind not in (None, group):
                skipped.append((rel, file_kind))
                continue
        if is_dir(root / rel, ports=ports) and _kind(os.path.normpath(rel), ports=ports) is None:
            legs, ignored, more = _folder_legs(root, rel, group, ports=ports)
            out += legs
            skipped += ignored
            words += more
        else:
            out.append((kind, rel))
    return out, skipped, words
