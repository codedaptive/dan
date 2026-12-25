import os

from dan.hooks.words.brace_words import brace_words
from dan.hooks.words.glob_matches import glob_matches
from dan.hooks.zone_guard.orc_pathspec import orc_pathspec
from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.designer_seat import designer_seat
from dan.hooks.zone_guard.docs_seat import docs_seat
from dan.hooks.zone_guard.expand_target import expand_target
from dan.hooks.zone_guard.manifest_table import manifest_table
from dan.hooks.zone_guard.may_name_interface import may_name_interface
from dan.hooks.zone_guard.refuse_unplaced_interface import refuse_unplaced_interface
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.session_value import session_value


def _read(ctx, known, cwd, git):
    if not known or "`" in known or (cwd is None and not os.path.isabs(known)):
        return None
    if git and known.startswith(":"):
        path = orc_pathspec(ctx, known, cwd)
        return [path] if path else []
    matches = glob_matches(ctx, known, cwd)
    if isinstance(matches, str):
        return matches
    if git and not matches:
        matches = [known]
    return [resolve(ctx, path, cwd) for path in matches]


def workshop_word_paths(ctx, word: str, cwd: str | None, *, git: bool, destructive: bool,
                        line: str | None = None) -> list[str]:
    parts = brace_words(word)
    if parts is None:
        _refuse_interface(ctx, word, None, cwd)
        _refuse_unresolved(ctx, word)
        return []
    paths = []
    for part in parts:
        known = expand_target(ctx, part) if line is None else session_value(ctx, part, line)
        result = _read(ctx, known, cwd, git)
        if isinstance(result, list):
            paths.extend(result)
            continue
        _refuse_interface(ctx, part, known or part, cwd)
        if destructive or isinstance(result, str):
            _refuse_unresolved(ctx, part)
    return paths


def _refuse_interface(ctx, word, known, cwd):
    if cwd is not None:
        refuse_unplaced_interface(ctx, word)
    elif known is None or may_name_interface(known):
        refuse_unplaced_interface(ctx, word, may_name=True)


def _refuse_unresolved(ctx, word):
    if "workshop_files" in manifest_table(ctx) and not designer_seat(ctx) and not docs_seat(ctx):
        deny(f"{PKG_ROUTE}cannot resolve {word!r} to rule out workshop files; send the change to the designer")
