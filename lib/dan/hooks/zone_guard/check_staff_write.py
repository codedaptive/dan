from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.staff_refusal import staff_refusal
from dan.hooks.zone_guard.workshop_word_paths import workshop_word_paths


def check_staff_write(ctx, word: str, cwd: str | None, how: str, *, destructive: bool = False) -> None:
    for path in workshop_word_paths(ctx, word, cwd, git=False, destructive=True, line=ctx.state.TOP_LEVEL_COMMAND):
        why = staff_refusal(ctx, path, destructive=destructive)
        if why:
            deny(f"{PKG_ROUTE}{how} {why}")
