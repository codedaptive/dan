"""The runs test-one makes when PYTEST_ARGS names pytest files: those files only, one pytest process per folder's
files, as planned files run (INTERFACE.md)."""
import sys
from pathlib import Path

from dan.paths.env_name import env_name
from dan.zone.storage import is_file


def _file_part(word: str, root: Path, *, ports) -> str | None:
    """The word's path part (before any `::`), repo-relative, when it is an existing `.py` file, of any name, whose
    path resolves inside `root`."""
    part = word.split("::", 1)[0]
    path, base = ports.files.resolve(root / part), ports.files.resolve(root)
    if path.suffix != ".py" or not is_file(path, ports=ports) or not path.is_relative_to(base):
        return None
    return str(path.relative_to(base))


def _pytest_files(words: list[str], root: Path, group: str, *, ports) -> tuple[list[tuple[str, str]], list[str]] | None:
    """None when no word names a pytest file: a word whose path part before any `::` is an existing `.py` file (any
    name) inside `root`. Otherwise one ("py", word) run per such file and `::` part, each once, in the order given, and the other
    words as the pytest words. Two words are the same file when their resolved repo-relative paths and their `::`
    parts are equal (pkg/t.py and ./pkg/t.py): the first spelling runs and the rest are passed to pytest nowhere.
    run_planned runs them as planned files: one pytest process per folder's files (with
    --continue-on-collection-errors for two or more), so a FAIL line names the files that failed; a word with a `::`
    part is a process of its own. A file whose group (folder_kind, unit for a file under no kind folder) is not
    `group`, the run's, is refused: one line on stderr naming each such file and its group, and exit 2."""
    parts = {word: _file_part(word, root, ports=ports) for word in words}
    first: dict[tuple[str, str], str] = {}
    for word, part in parts.items():
        if part is not None:
            first.setdefault((part, word.partition("::")[2]), word)
    if not first:
        return None
    _refuse_other_groups(list(dict.fromkeys(part for part, _ in first)), group, ports=ports)
    return [("py", word) for word in first.values()], [word for word in words if parts[word] is None]


def _refuse_other_groups(paths: list[str], group: str, *, ports) -> None:
    """Exit 2, after one stderr line, when any of `paths` belongs to a group other than `group`."""
    other: dict[str, list[str]] = {}
    for path in paths:
        if (kind := ports.rules.folder_kind(path) or "unit") != group:
            other.setdefault(kind, []).append(path)
    if not other:
        return
    named = "; ".join(f"{' '.join(files)} (the {kind} group's), run them with {env_name('CODETEAM_TEST_GROUP')}={kind}"
                      for kind, files in other.items())
    print(f"zone-tool test-one: PYTEST_ARGS names test files of another group than this run's ({group}): {named}",
          file=sys.stderr)
    raise SystemExit(2)
