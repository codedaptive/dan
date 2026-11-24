from harness_guard.in_harness import in_harness
from harness_guard.resolve import resolve
from harness_guard.unknown import unknown
from zone_guard.glob_matches import glob_matches


def placed(word, roots, where):
    """Why a write to `word` run in the folder `where` is refused, or None when it is not: (where, False) when the
    guard cannot know `where` (unknown), so no write there can be placed; (path, True) for the first path `word`
    names that, resolved against `where`, is in the harness. A `word` holding *, ? or [ names each file the shell
    matches it to (glob_matches), and itself as written when it matches none (bash then hands the pattern on
    literally). The flag says whether the guard could read what the refusal names."""
    if unknown(where):
        return where, False
    paths = glob_matches(word, where) or [word]
    return next(((p, True) for p in paths if in_harness(resolve(p, where), roots)), None)
