"""The run test-one makes when PYTEST_ARGS names pytest files: those files only, in one pytest call (one process per
folder when two files share a basename; INTERFACE.md)."""
import os
import sys
from pathlib import Path

from codeteam_folder_kind import folder_kind
from zone_tool._is_py_test import _is_py_test


def _file_part(word: str, root: Path) -> str | None:
    """The word's path part (before any `::`), repo-relative, when it is an existing pytest file by name whose path
    resolves inside `root`."""
    part = word.split("::", 1)[0]
    path, base = (root / part).resolve(), root.resolve()
    if not _is_py_test(os.path.basename(part)) or not path.is_file() or not path.is_relative_to(base):
        return None
    return str(path.relative_to(base))


def _pytest_files(words: list[str], root: Path, group: str) -> tuple[list[tuple[str, str]], list[str]] | None:
    """None when no word names a pytest file: a word whose path part before any `::` is an existing test_*.py or
    *_test.py inside `root`. Otherwise the runs and pytest words of one pytest call over those words' files, each
    once, in the order given: one ("py", <last file>) run, and the other words followed by the earlier files (after
    --continue-on-collection-errors when there are two or more), so the command ends with the files in order; a
    single run, since run_planned makes one process per folder. When two different files share a basename, pytest's
    prepend import mode cannot import both in one process, so each file is a ("py", file) run of its own and
    run_planned batches them per folder. A file whose group (folder_kind, unit for a file under no kind folder) is
    not `group`, the run's, is refused: one line on stderr naming each such file and its group, and exit 2."""
    parts = {word: _file_part(word, root) for word in dict.fromkeys(words)}
    files = [word for word, part in parts.items() if part is not None]
    if not files:
        return None
    _refuse_other_groups([parts[word] for word in files], group)
    others = [word for word in words if word not in files]
    paths = {parts[word] for word in files}
    if len({os.path.basename(path) for path in paths}) < len(paths):
        return [("py", word) for word in files], others
    batch = ["--continue-on-collection-errors"] if len(files) > 1 else []
    return [("py", files[-1])], others + batch + files[:-1]


def _refuse_other_groups(paths: list[str], group: str) -> None:
    """Exit 2, after one stderr line, when any of `paths` belongs to a group other than `group`."""
    other: dict[str, list[str]] = {}
    for path in paths:
        if (kind := folder_kind(path) or "unit") != group:
            other.setdefault(kind, []).append(path)
    if not other:
        return
    named = "; ".join(f"{' '.join(files)} (the {kind} group's), run them with CODETEAM_TEST_GROUP={kind}"
                      for kind, files in other.items())
    print(f"zone-tool test-one: PYTEST_ARGS names test files of another group than this run's ({group}): {named}",
          file=sys.stderr)
    raise SystemExit(2)
