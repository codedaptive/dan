"""Which roots can hold repo integration tests (D491, creator #4379 Q-stage2-reach2, mode (a)).

RITs are written against a kit's public surface, so they live in a test target or test folder, never inside a
library's own modules: a crate root would run its library's ZITs through tessera's test_one.sh, which ORs a name
filter with `integration::`. A root that holds no file naming the selector at a word start gets no step, since a
filtered run of nothing passes having proved nothing, and `inherit_` must not count as `rit_`. The check reads text,
not test names: a selector named only in a comment still makes a step that runs no test.
"""
from pathlib import Path

from dan.paths.skipped_folder import skipped_folder
from dan.testsel.selector_at_word_start import selector_at_word_start

TEST_SEGMENTS = {"tests", "Tests", "__tests__"}
SKIPPED = {"target", ".build", "node_modules"}


def _names(store, folder: Path, selector: str) -> bool:
    for where, dirs, files in store.walk(folder):
        dirs[:] = [d for d in dirs if not skipped_folder(d, SKIPPED)]
        for name in files:
            try:
                if selector_at_word_start(store.read_text(Path(where) / name, errors="replace"), selector):
                    return True
            except OSError:
                continue
    return False


def rit_roots(tree, roots: list[str], selector: str, *, files) -> list[str]:
    """The roots, in their order, with a path segment `tests`, `Tests` or `__tests__` and a file under them (not in
    target/, .build/, node_modules/ or a dot folder) that holds `selector` at a word start."""
    return [root for root in roots
            if TEST_SEGMENTS & set(root.strip("/").split("/")) and _names(files, Path(tree) / root, selector)]
