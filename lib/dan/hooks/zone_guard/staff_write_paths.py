from collections.abc import Iterator

from dan.hooks.words.glued_tilde import glued_tilde
from dan.hooks.zone_guard.quoted_tilde import quoted_tilde
from dan.hooks.zone_guard.workshop_word_paths import workshop_word_paths


def staff_write_paths(ctx, word: str, cwd: str | None, *, git: bool = False,
                      destructive: bool = True) -> Iterator[str]:
    """The paths a staff write word or git pathspec names: a quoted ~ word is read at HOME and as ./~."""
    for reading in [word, glued_tilde(word)] if quoted_tilde(ctx, word) else [word]:
        yield from workshop_word_paths(ctx, reading, cwd, git=git, destructive=destructive,
                                       line=None if git else ctx.state.TOP_LEVEL_COMMAND)
