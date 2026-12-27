import re

from dan.hooks.words.drop_comments import drop_comments
from dan.hooks.words.shell_reader import ShellReader
from dan.hooks.words.text_slots import text_slots
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.first_operand import first_operand
from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.split_redirects import split_redirects

_EXPANSION = re.compile(r"[$`]")


def _mask(m):
    return _EXPANSION.sub("x", m[0])


def _mask_piece(m):
    return ShellReader.ESCAPED.sub(_mask, m[0]) if m[0][0] == '"' else _mask(m)


def _expands(words):
    return any(map(_EXPANSION.search, words))


def _literal(ctx, words, count):
    """Whether the shell leaves as text each `$` and backtick in the last `count` of `words`, a command's words: each is
    in single quotes or after a backslash on the top-level line. False when that line does not show it: a command of a
    line nested in it, a line holding `<<`, or words it does not hold as they are."""
    line = ctx.state.TOP_LEVEL_COMMAND
    if ctx.state._depth != 1 or "<<" in line:
        return False
    line = drop_comments(line)
    try:
        raw, masked = tokens(line), tokens(ShellReader.PIECE.sub(_mask_piece, line))
    except ValueError:
        return False
    if list(map(len, raw)) != list(map(len, masked)):
        return False
    tail = words[1:]
    found = [split_redirects(plain)[0][-count:] for seg, plain in zip(segments(raw), segments(masked))
             if split_redirects(seg)[0][-len(tail):] == tail]
    return bool(found) and not any(map(_expands, found))


def say_body(ctx, cmd: str, words: list[str]) -> list[str]:
    """The message at the end of `words`, a `say` command of the program `cmd`: the words after its manifest, channel,
    sender, type and to. Empty for another command, for a say with no message, and for a message in which the shell
    expands something, or may (_literal)."""
    if first_operand(words[1:]) != "say":
        return []
    args = words[words.index("say", 1) + 1:]
    slots = text_slots(cmd, "say", args)
    if not slots:
        return []
    body = args[slots[0]:]
    return body if not _expands(body) or _literal(ctx, words, len(body)) else []
