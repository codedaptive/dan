from pathlib import Path

from dan.hooks.session import Session
from dan.hooks.words.brace_words import brace_words
from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.words.glob_matches import glob_matches
from dan.hooks.zone_guard.memory_file_refusal import memory_file_refusal
from dan.hooks.zone_guard.punctuation_value import punctuation_value
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.session_value import session_value
from dan.hooks.zone_guard.short_option_values import short_option_values
from dan.model.handoffs_dir import HANDOFFS_DIR


def _candidates(word):
    yield word
    for i, char in enumerate(word):
        if char == "=":
            yield word[i + 1:]
    yield from short_option_values(word)
    if (value := punctuation_value(word)) is not None:
        yield value


def _unreadable(ctx, part):
    for text in (part.casefold(), ctx.state.TOP_LEVEL_COMMAND.casefold()):
        if "team/ledger" in text or HANDOFFS_DIR.as_posix() in text:
            deny(f"{PKG_ROUTE}reading `{part}`: the guard cannot resolve it (an unknown `$`, a backtick, "
                 "or a relative path after a cd it cannot read) on a line that names a team's ledger, "
                 "so it refuses it (herdr-core §10.8.3); write the path out")


def _paths(ctx, part, cwd):
    known = session_value(ctx, part, ctx.state.TOP_LEVEL_COMMAND)
    if known is None or "`" in known or "$" in known or (cwd is None and not Path(known).is_absolute()):
        _unreadable(ctx, part)
        return
    matches = glob_matches(ctx, known, cwd)
    if isinstance(matches, str):
        deny(f"{PKG_ROUTE}reading `{part}`: {matches}")
    for match in matches or [known]:
        yield resolve(ctx, match, cwd)


def _parts(ctx, args):
    for word in args:
        for candidate in _candidates(word):
            parts = brace_words(candidate)
            if parts is None:
                _unreadable(ctx, candidate)
            else:
                yield from parts


def check_memory_reads(ctx: Session, args: list[str], cwd: str | None) -> None:
    for part in _parts(ctx, args):
        for path in _paths(ctx, part, cwd):
            why = memory_file_refusal(ctx, path, "read")
            if why:
                deny(f"{PKG_ROUTE}reading {why}")
