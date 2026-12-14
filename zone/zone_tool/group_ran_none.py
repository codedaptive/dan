"""Whether a Swift package's integration or validation run ran no test at all (group_ran_none)."""
import re as _re
from pathlib import Path

# The shared rule for a line that shows a test ran.
from lane_shows_ran import lane_shows_ran
from dan.failures.strip_colour import lane_strip_colour

from zone_tool.package_of import package_of

# The folder a group's test targets live under, by moot's rule (scripts/moot-test): a target whose path is that
# folder or below it belongs to the group. A target with no path: is read as having none: SwiftPM's default
# Tests/<name> is not seen by this text read.
GROUP_FOLDERS = {"integration": "Tests/Integration", "validation": "Tests/Validation"}
TEST_TARGET = _re.compile(r"\.testTarget\s*\(")
PATH = _re.compile(r'\bpath\s*:\s*"([^"]*)"')


def _target_paths(text):
    """The path: of each .testTarget in a Package.swift's text, None for a target without one; a target's span ends
    at the parenthesis that closes its call."""
    paths = []
    for m in TEST_TARGET.finditer(text):
        depth, end = 1, m.end()
        while depth and end < len(text):
            depth += {"(": 1, ")": -1}.get(text[end], 0)
            end += 1
        found = PATH.search(text, m.end(), end)
        paths.append(found.group(1) if found else None)
    return paths


def _in_folder(path, folder):
    """Whether a target path, leading "./" stripped, is the folder or below it; a target with no path is not."""
    if path is None:
        return False
    while path.startswith("./"):
        path = path[2:]
    return path.rstrip("/") == folder or path.startswith(folder + "/")


def group_ran_none(root: Path, scope: str | None, group: str, lines: list[str]) -> str | None:
    """The reason a run that exited 0 is a FAIL, or None: the run proves the integration or validation group, its
    --scope DIR's package (package_of) has a Package.swift declaring a .testTarget whose path: is under that group's
    folder, and no line of the run's whole log, colour stripped, shows a test ran (the shared rule, lane_shows_ran).
    When package_of finds no package below the worktree root for a DIR at or under it, the worktree's own
    Package.swift counts: package_of gives None for the root itself, which scope_dirs reads as the whole tree.
    A green run that ran no test while the package declares a test target of its group proves nothing about that
    group, so it must not record PASS or NO TESTS.

    The manifest is read as text, with no Swift toolchain: that is the known limit. A path: computed in Swift (a
    variable, a string built at run time) is not seen, and neither is SwiftPM's default Tests/<name> for a target
    with no path:; either such target is read as having no path, so it never counts as the group's."""
    folder = GROUP_FOLDERS.get(group)
    if folder is None or not scope:
        return None
    rroot, target = root.resolve(), (root / scope).resolve()
    package = package_of(root, scope) or (rroot if target == rroot or rroot in target.parents else None)
    if package is None or not (package / "Package.swift").is_file():
        return None
    manifest = package / "Package.swift"
    if not any(_in_folder(p, folder) for p in _target_paths(manifest.read_text(errors="replace"))):
        return None
    if any(lane_shows_ran(plain) for plain in map(lane_strip_colour, lines)):
        return None
    return (f"{manifest.relative_to(rroot)} declares {group} test targets under {folder}/ "
            f"but the run executed no test")
