from harness_guard.in_harness import in_harness
from harness_guard.resolve import resolve
from harness_guard.unknown import unknown
from glob_matches import glob_matches


def placed(word, roots, where):
    """Why a write to `word` run in the folder `where` is refused, or None when it is not: (where, False) when the
    guard cannot know `where` (unknown), so no write there can be placed; (path, True) for the first path `word`
    names that, resolved against `where`, is in the harness. A `word` holding *, ? or [ names each file the shell
    matches it to (glob_matches), and itself as written when it matches none (bash then hands the pattern on
    literally); (word and the cap, False) when a recursive (`**`) pattern matches more than GLOB_CAP files or its
    walk reads more than FOLDER_CAP folders (glob_matches' caps, the one passed named), which the guard stops
    reading, so any of them may be in the harness. The flag says whether the guard could read what
    the refusal names."""
    if unknown(where):
        return where, False
    paths = glob_matches(word, where)
    if isinstance(paths, str):
        return f"{word} (a recursive pattern that {paths})", False
    paths = paths or [word]
    return next(((p, True) for p in paths if in_harness(resolve(p, where), roots)), None)
