import os

from brace_words import brace_words
from glob_matches import glob_matches
from orc_pathspec import orc_pathspec
from zone_guard.config import PKG_ROUTE
from zone_guard.deny import deny
from zone_guard.designer_seat import designer_seat
from zone_guard.docs_seat import docs_seat
from zone_guard.expand_target import expand_target
from zone_guard.manifest_table import manifest_table
from zone_guard.resolve import resolve


def _read(word, cwd, git):
    known = expand_target(word)
    if not known or "`" in known or (cwd is None and not os.path.isabs(known)):
        return None
    if git and known.startswith(":"):
        path = orc_pathspec(known, cwd)
        return [path] if path else []
    matches = glob_matches(known, cwd)
    if isinstance(matches, str):
        return matches
    if git and not matches:
        matches = [known]
    return [resolve(path, cwd) for path in matches]


def workshop_word_paths(word: str, cwd: str | None, *, git: bool, destructive: bool) -> list[str]:
    parts = brace_words(word)
    if parts is None:
        _refuse_unresolved(word)
        return []
    paths = []
    for part in parts:
        result = _read(part, cwd, git)
        if isinstance(result, list):
            paths.extend(result)
        elif destructive or isinstance(result, str):
            _refuse_unresolved(part)
    return paths


def _refuse_unresolved(word):
    if "workshop_files" in manifest_table() and not designer_seat() and not docs_seat():
        deny(f"{PKG_ROUTE}cannot resolve {word!r} to rule out workshop files; send the change to the designer")
