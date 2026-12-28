import os

from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.stream_script_word import stream_script_word
from dan.model.errors import TextError


def sed_read_script(ctx, word: str, cwd: str | None) -> str | None:
    if stream_script_word(word) or (cwd is None and not os.path.isabs(ctx.expand(word))):
        return None
    path = resolve(ctx, word, cwd)
    if not ctx.isfile(path):
        return None
    try:
        return ctx.ports.files.read_text(path)
    except (OSError, TextError):
        return None
