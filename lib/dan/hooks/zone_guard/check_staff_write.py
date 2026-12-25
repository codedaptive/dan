from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.staff_refusal import staff_refusal
from dan.hooks.zone_guard.staff_write_paths import staff_write_paths


def check_staff_write(ctx, word: str, cwd: str | None, how: str, *, destructive: bool = False) -> None:
    for path in staff_write_paths(ctx, word, cwd):
        why = staff_refusal(ctx, path, destructive=destructive)
        if why:
            deny(f"{PKG_ROUTE}{how} {why}")
