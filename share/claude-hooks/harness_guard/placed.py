from harness_guard.in_harness import in_harness
from harness_guard.resolve import resolve
from harness_guard.unknown import unknown


def placed(word, roots, where):
    """Why a write to `word` run in the folder `where` is refused, or None when it is not: (where, False) when the
    guard cannot know `where` (unknown), so no write there can be placed; (word, True) when `word`, resolved against
    `where`, is in the harness. The flag says whether the guard could read what the refusal names."""
    if unknown(where):
        return where, False
    return (word, True) if in_harness(resolve(word, where), roots) else None
