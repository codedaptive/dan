"""Whether a Swift package's integration or validation run ran no test at all (group_ran_none)."""
import re as _re
from pathlib import Path

# The shared whole-output rule's test for a line that shows a test ran (private there; the lead asks the share lane
# to make it public).
from lane_ran_no_tests import _shows_ran
from lane_strip_colour import lane_strip_colour

from zone_tool.package_of import package_of

# The folder a group's test targets live under, by moot's rule (scripts/moot-test): a target whose path is that
# folder or below it belongs to the group. A target with no path: is read as having none: SwiftPM's default
# Tests/<name> is not seen by this text read.
GROUP_FOLDERS = {"integration": "Tests/Integration", "validation": "Tests/Validation"}
TEST_TARGET = _re.compile(r"\.testTarget\s*\(")
PATH = _re.compile(r'\bpath\s*:\s*"([^"]*)"')
# Swift Testing's count of 1 or more, which the shared rule (_shows_ran) does not count yet; kept here so a package
# whose tests are all Swift Testing is not failed as having run none.
SWIFT_TESTING_RAN = _re.compile(r"\bTest run with [1-9]\d* tests?\b")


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
    folder, and no line of the run's whole log, colour stripped, shows a test ran (the shared rule's _shows_ran, or a
    Swift Testing count above 0). A green run that ran no test while the package has tests of its group proves nothing
    about that group, so it must not record PASS or NO TESTS.

    The manifest is read as text, with no Swift toolchain: that is the known limit. A path: computed in Swift (a
    variable, a string built at run time) is not seen, and neither is SwiftPM's default Tests/<name> for a target
    with no path:; either such target is read as having no path, so it never counts as the group's."""
    folder = GROUP_FOLDERS.get(group)
    if folder is None or not scope:
        return None
    package = package_of(root, scope)
    if package is None or not (package / "Package.swift").is_file():
        return None
    manifest = package / "Package.swift"
    if not any(_in_folder(p, folder) for p in _target_paths(manifest.read_text(errors="replace"))):
        return None
    if any(_shows_ran(plain) or SWIFT_TESTING_RAN.search(plain) for plain in map(lane_strip_colour, lines)):
        return None
    return (f"{manifest.relative_to(root.resolve())} declares {group} test targets under {folder}/ "
            f"but the run executed no test")
