from dan.hooks.harness_guard.in_harness import in_harness
from dan.hooks.harness_guard.resolve import resolve
from dan.hooks.harness_guard.stand_ins import STAND_INS
from dan.hooks.harness_guard.unknown import unknown
from dan.hooks.words.glob_matches import glob_matches

# What glob_matches is given for each stand-in (quoted_literal): its character escaped as a one-character class where
# the character means something to glob (`~` included, so expanduser leaves a literal one alone), else itself.
_GLOB_LITERAL = {ord(stand_in): f"[{c}]" if c in "*?[]~" else c for c, stand_in in STAND_INS.items()}


def placed(ctx, word, roots, where):
    """Why a write to `word` run in the folder `where` is refused, or None when it is not: (where, False) when the
    guard cannot know `where` (unknown: a folder resolve() gave is known whatever its name holds, so a cd to a quoted
    `/out/c$d` places its writes there), so no write there can be placed; (path, True) for the first path `word`
    names that, resolved against `where`, is in the harness. A `word` holding *, ? or [ names each file the shell
    matches it to (glob_matches), and itself as written when it matches none (bash then hands the pattern on
    literally); (word and the cap, False) when a recursive (`**`) pattern matches more than GLOB_CAP files or its
    walk reads more than FOLDER_CAP folders (glob_matches' caps, the one passed named), which the guard stops
    reading, so any of them may be in the harness. The flag says whether the guard could read what
    the refusal names. A quoted pattern character (a stand-in) is matched literally; a file it matches whose name starts
    with `~` is judged as `./~...`, since the shell expands no `~` a match gives (a word glob_matches hands back
    unmatched, as written, keeps its `~`)."""
    if unknown(where):
        return where, False
    pattern = word.translate(_GLOB_LITERAL)
    paths = glob_matches(ctx, pattern, where)
    if isinstance(paths, str):
        return f"{word} (a recursive pattern that {paths})", False
    paths = [f"./{p}" if p.startswith("~") and p != pattern else p for p in paths] or [word]
    return next(((p, True) for p in paths if in_harness(resolve(ctx, p, where), roots)), None)
