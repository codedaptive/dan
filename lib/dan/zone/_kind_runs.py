"""The test-one runs of a kinds-by-name run, with pytest kept from collecting files of another kind."""
import os
from pathlib import Path

from dan.zone._pytest_name import _is_py_test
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
        files.setdefault(owner, []).extend(os.path.join(folder, n) for n in names if _is_py_test(n))
    return roots, files


def _under(path: str, folder: str) -> bool:
    return path.startswith(folder + "/")


def _folder_legs(root: Path, rel: str, group: str, *, ports) -> tuple[list[tuple[str, str]], list[str]]:
    """The legs and pytest words for one folder run whose own kind is None."""
    roots, files = _owners(root, os.path.normpath(rel), ports=ports)
    own = [r for r, k in roots.items() if k == group]
    other = [r for r, k in roots.items() if k != group]
    legs = sorted(r for r in own if files.get(r))
    if group != "unit" and files.get(None) and legs:
        return [("py", rel)] + [("py", g) for g in legs], [f"--ignore={d}" for d in sorted(other + own)]
    kept = any(not any(_under(f, d) for d in other) for found in files.values() for f in found)
    nested = [("py", g) for g in legs if any(_under(g, d) for d in other)]
    return ([("py", rel)] if kept else []) + nested, [f"--ignore={d}" for d in sorted(other)]


def _kind_runs(runs: list[tuple[str, str]], root: Path, group: str, *, ports) \
        -> tuple[list[tuple[str, str]], list[tuple[str, str]], list[str]]:
    """The runs of a kinds-by-name run (CODETEAM_KINDS_BY_NAME=1), or of owned paths in any run, the paths it skips
    as (rel, kind) and the words every pytest leg gets, so pytest never imports a test file of another kind.

    A pytest file whose folder names a kind other than `group` is skipped with that kind; zone.mk's
    own `make zone-test-one` of such a file alone makes its kind the group, so there it is kept. For a pytest folder under
    no named folder, a region root is a folder below it whose kind differs from its parent's. Every region root of
    another kind is ignored (--ignore). In an integration or validation run of a folder that holds unnamed test files
    and some `group` region root holding tests, the folder is split: the folder itself, then each `group` region root
    holding tests as a leg of its own, sorted, with the `group` region roots ignored too. Only the folder's leg holds
    unnamed items, so with kinds by name only it runs the kinds plugin's unit probe, which re-collects with the same
    --ignore words; without the plugin the split changes only the process count, the folder's leg running its unnamed
    tests as pytest collects them.
    Otherwise the folder is kept when a test file lies outside every ignored root, followed by each `group` region
    root holding tests that lies under an ignored root, sorted. The words are shared by every pytest leg of the run:
    pytest never ignores a process's own path argument, and a folder is always a process of its own. Every other run
    is kept as it is, in order."""
    kept, skipped = [], []
    for kind, rel in runs:
        file_kind = ports.rules.folder_kind(os.path.normpath(rel))
        if kind == "py" and rel.endswith(".py") and is_file(root / rel, ports=ports) and file_kind not in (None, group):
            skipped.append((rel, file_kind))
        else:
            kept.append((kind, rel))
    out, words = [], []
    for kind, rel in kept:
        if kind == "py" and is_dir(root / rel, ports=ports) and _kind(os.path.normpath(rel), ports=ports) is None:
            legs, more = _folder_legs(root, rel, group, ports=ports)
            out += legs
            words += more
        else:
            out.append((kind, rel))
    return out, skipped, words
