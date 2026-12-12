from zone_guard import state
from zone_guard.config import PKG_ROUTE
from zone_guard.deny import deny
from zone_guard.staff_refusal import staff_refusal
from zone_guard.workshop_word_paths import workshop_word_paths


def check_staff_write(word: str, cwd: str | None, how: str, *, destructive: bool = False) -> None:
    for path in workshop_word_paths(word, cwd, git=False, destructive=True, line=state.TOP_LEVEL_COMMAND):
        why = staff_refusal(path, destructive=destructive)
        if why:
            deny(f"{PKG_ROUTE}{how} {why}")
