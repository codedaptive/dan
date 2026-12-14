"""The first Rust test file of a folder whose path places it in a group by folder kind (cargo_group_tests)."""
from collections.abc import Mapping
from pathlib import Path

from dan.paths.testfile_rules import is_test_file
from dan.zone.configured_manifest import configured_manifest
from dan.zone.plan import TEST_ONE_SKIP_DIRS
from dan.zone.storage import walk


def cargo_group_tests(folder: Path, group: str, root: Path, environ: Mapping[str, str], *, ports) -> str | None:
    """The first .rs file under folder, in sorted order of its path relative to folder (posix), that is a test file
    by path (is_test_file on its path relative to root, with the team manifest's `[land] test_globs`) and whose
    folder kind (folder_kind of the path relative to folder: the deepest folder named unit, integration or
    validation) is group; None when there is none. The file's content is never read."""
    globs = (configured_manifest(environ, ports=ports) or {}).get("land", {}).get("test_globs", [])
    found = []
    for dirpath, dirnames, filenames in walk(folder, ports=ports):
        # Dot folders, the folders test-one skips and cargo's default build folder hold no test of the folder's own.
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in TEST_ONE_SKIP_DIRS | {"target"}]
        found += [Path(dirpath, name).relative_to(folder).as_posix() for name in filenames if name.endswith(".rs")]
    return next((rel for rel in sorted(found) if ports.rules.folder_kind(rel) == group
                 and is_test_file((folder / rel).relative_to(root).as_posix(), globs)), None)
