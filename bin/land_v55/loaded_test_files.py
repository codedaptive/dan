from __future__ import annotations

import re
import sys
from collections.abc import Callable
from pathlib import PurePosixPath

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs
_WILD = "\0"  # raw_test_loads's mark for a formatted value's place in a chain's text; no path holds a NUL


def loaded_test_files(team: Team, commit: str, paths: list[str], files: list[str]) -> list[str]:
    """The repo-local .py files that the test files under paths load, transitively, in first-found order, without
    those paths already cover: a test in a sparse folder that imports or runs a file outside it (a tests/integration
    helper put on sys.path, a script run by path) fails there unless the folder holds that file too. files is the
    whole file list of commit's tree. The seeds are its .py files that paths cover and that have a "tests" path part.
    A load is an absolute `import m` or `from m import x` (m.py or m/__init__.py in the importing file's folder, else
    at the repo root, else the one file in files ending in /m.py; a dotted m as its path; a standard-library name
    loads nothing), each m.x of a `from m import x` found the same way (`from share import m` loads share/m.py), an
    importlib.import_module of a literal (as `import m`), a string constant ending in .py, or the string constants
    of a `/` chain joined with "/"
    (Path(__file__).parents[3] / "tests" / "x.py"): that path when files has it, else the one file ending in /<it>;
    a chain with an f-string (_here / f"m_{x}.py") is a pattern: it loads all the files it matches under the reading
    file's folder, else at the repo root, else those ending in /<it>, and none when its last component has no
    literal text besides the extension (_chain_files).
    Each file found is read and followed in turn. raw_test_loads walks the files followed: one `git ls-tree -r` of
    commit per call, then, per round that has blobs it has not walked before in this process, one
    `git cat-file --batch`, in team.repo through the real subprocess module. Only the raw walk is kept by blob id; what
    it names is resolved against files on each call. Best effort: an empty commit, a failed read or a file that does not
    parse loads nothing; nothing here raises."""
    covered = _covered_by(paths)
    seeds = [f for f in files if f.endswith(".py") and "tests" in f.split("/") and covered(f)]
    if not commit or not seeds:
        return []
    known, names = set(files), {}
    for f in files:
        names.setdefault(f.rsplit("/", 1)[-1], []).append(f)
    found, wave, walks = dict.fromkeys(seeds), seeds, host.raw_test_loads(team, commit)
    while wave:
        new = dict.fromkeys(f for path, events in walks(wave).items()
                            for f in _resolved(path, events, known, names) if f not in found)
        found.update(new)
        wave = list(new)
    return [f for f in found if not covered(f)]


def _covered_by(paths: list[str]) -> Callable[[str], bool]:
    # "." or "" covers all; any other p covers itself, without a trailing "/", and the paths under it.
    if any(p in (".", "") for p in paths):
        return lambda path: True
    tops = {p.rstrip("/") for p in paths}
    return lambda path: path in tops or any(path[:i] in tops for i, ch in enumerate(path) if ch == "/")


def _resolved(path: str, events: list[tuple[str, str]], known: set[str], names: dict[str, list[str]]) -> list[str]:
    """The files of known that path's raw_test_loads events name, in the events' order."""
    loads = []
    for kind, text in events:
        if kind == "module":
            loads.append(_module(path, text, known, names))
        elif kind == "chain":
            loads += _chain_files(path, text, known, names)
        else:
            loads.append(_file(text, known, names))
    return [f for f in loads if f]


def _chain_files(path: str, text: str, known: set[str], names: dict[str, list[str]]) -> list[str | None]:
    """The files a `/` chain's text names: its str constants and f-strings joined with "/", each formatted value as a
    _WILD that stands for any text inside one path component. A plain path is one file, as _file finds it. A pattern
    loads all its matches under path's folder, else at the repo root, else those ending in /<pattern>; none when its
    last component has no literal text besides the extension, so f"{x}.py" never pulls in a whole folder."""
    if _WILD not in text:
        return [_file(text, known, names) if text else None]
    if not text.rsplit("/", 1)[-1].replace(_WILD, "").rsplit(".", 1)[0]:
        return []
    rx, folder = _wild_rx(text), str(PurePosixPath(path).parent)
    tries = ("" if folder == "." else re.escape(folder + "/")) + rx, rx, ".*/" + rx
    # Every try ends in the last component's pattern, which spans no "/": only files of a matching name can match.
    last = re.compile(_wild_rx(text.rsplit("/", 1)[-1]))
    candidates = {f for name, fs in names.items() if last.fullmatch(name) for f in fs}
    return next((m for t in tries if (m := sorted(f for f in candidates if re.fullmatch(t, f)))), [])


def _wild_rx(text: str) -> str:
    return "[^/]*".join(re.escape(piece) for piece in text.split(_WILD))


def _module(importer: str, module: str, known: set[str], names: dict[str, list[str]]) -> str | None:
    if module.split(".")[0] in sys.stdlib_module_names:
        return None
    rel = module.replace(".", "/")
    # The importer's folder first (a test's sibling helper), then the repo root (a package run from the root).
    folders = (PurePosixPath(importer).parent, PurePosixPath("."))
    local = next((str(f / c) for f in folders for c in (f"{rel}.py", f"{rel}/__init__.py") if str(f / c) in known),
                 None)
    return local or _ending(f"{rel}.py", names)


def _file(name: str, known: set[str], names: dict[str, list[str]]) -> str | None:
    return name if name in known else _ending(name, names)


def _ending(name: str, names: dict[str, list[str]]) -> str | None:
    """The one file ending in /<name>, or None when none or several do."""
    matches = [f for f in names.get(name.rsplit("/", 1)[-1], []) if f.endswith("/" + name)]
    return matches[0] if len(matches) == 1 else None
