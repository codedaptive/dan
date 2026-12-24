import os

from dan.hooks.words.brace_words import brace_words
from dan.hooks.words.glob_matches import glob_matches
from dan.hooks.zone_guard.orc_pathspec import orc_pathspec
from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.designer_seat import designer_seat
from dan.hooks.zone_guard.docs_seat import docs_seat
from dan.hooks.zone_guard.brace_targets import brace_targets
from dan.hooks.zone_guard.manifest_table import manifest_table
from dan.hooks.zone_guard.repo_layout import LAYOUT_FILE
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.session_value import session_value
from dan.hooks.zone_guard.worktree_root import worktree_root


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


def _session_targets(ctx, word, line):
    parts = brace_words(word)
    return None if parts is None else [(part, session_value(ctx, part, line)) for part in parts]


def workshop_word_paths(ctx, word: str, cwd: str | None, *, git: bool, destructive: bool,
                        line: str | None = None) -> list[str]:
    targets = brace_targets(ctx, word) if line is None else _session_targets(ctx, word, line)
    if targets is None:
        _refuse_unresolved(ctx, word, cwd)
        return []
    paths = []
    for part, known in targets:
        result = _read(ctx, known, cwd, git)
        if isinstance(result, list):
            paths.extend(result)
        elif destructive or isinstance(result, str):
            _refuse_unresolved(ctx, part, cwd)
    return paths


def _refuse_unresolved(ctx, word, cwd):
    root = worktree_root(ctx, cwd) if cwd is not None else None
    layout = root is not None and ctx.lexists(root / LAYOUT_FILE)
    if not layout and "workshop_files" not in manifest_table(ctx):
        return
    if not designer_seat(ctx) and (layout or not docs_seat(ctx)):
        deny(f"{PKG_ROUTE}cannot resolve {word!r} to rule out workshop files; send the change to the designer")
