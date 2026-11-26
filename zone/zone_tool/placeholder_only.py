"""Whether a --scope folder holds nothing but placeholder files, so no test can be in it (placeholder_only)."""
import os
from pathlib import Path

from zone_tool.package_of import package_of

# The names a folder kept only to exist holds. .DS_Store because Finder writes it into any folder it shows.
PLACEHOLDERS = frozenset({".gitkeep", ".keep", ".DS_Store"})
# A package manifest of any port: one at any depth makes the folder code to test.
MANIFESTS = ("Cargo.toml", "Package.swift", "pyproject.toml", "setup.py", "package.json")


def placeholder_only(root: Path, d: str | None) -> bool:
    """True when DIR is a folder inside the worktree and not the worktree itself, no package lies at or above it
    (package_of, or the worktree's own Package.swift, which group_ran_none counts as DIR's package), no package
    manifest (MANIFESTS) lies at any depth under it, and every file under it on disk, ignored and untracked ones
    included, is a placeholder (PLACEHOLDERS). A folder with no files at all counts. A placeholder folder inside a
    package is False: the package's own run and its group gate decide it."""
    if not d:
        return False
    rroot, p = root.resolve(), (root / d).resolve()
    if rroot not in p.parents or not p.is_dir() or package_of(root, d) is not None:
        return False
    # The root's own Package.swift counts, as group_ran_none counts it; a root Cargo.toml does not: package_of stops below the root.
    if (rroot / "Package.swift").is_file():
        return False
    for _, _, files in os.walk(p):
        if any(name in MANIFESTS for name in files) or not PLACEHOLDERS.issuperset(files):
            return False
    return True
