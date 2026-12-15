"""Read SwiftPM test target declarations without evaluating the manifest."""
import re

# The folder a group's test targets live under, by moot's rule (scripts/moot-test): a target whose path is that
# folder or below it belongs to the group. A target with no path: is read as having none: SwiftPM's default
# Tests/<name> is not seen by this text read.
GROUP_FOLDERS = {"integration": "Tests/Integration", "validation": "Tests/Validation"}
TEST_TARGET = re.compile(r"\.testTarget\s*\(")
PATH = re.compile(r'\bpath\s*:\s*"([^"]*)"')
NAME = re.compile(r'\bname\s*:\s*"([^"]+)"')


def swift_targets(text):
    """Yield the literal name and path of each .testTarget, using None for absent fields.
    A target's span ends at the parenthesis that closes its call."""
    for m in TEST_TARGET.finditer(text):
        depth, end = 1, m.end()
        while depth and end < len(text):
            depth += {"(": 1, ")": -1}.get(text[end], 0)
            end += 1
        found = PATH.search(text, m.end(), end)
        name = NAME.search(text, m.end(), end)
        yield (name.group(1) if name else None, found.group(1) if found else None)


def in_folder(path, folder):
    """Whether a target path, leading "./" stripped, is the folder or below it; a target with no path is not."""
    if path is None:
        return False
    while path.startswith("./"):
        path = path[2:]
    return path.rstrip("/") == folder or path.startswith(folder + "/")
