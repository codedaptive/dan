from dan.hooks.words.brace_words import brace_words
from dan.hooks.words.glob_matches import glob_matches
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.tilde_readings import tilde_readings


def _spread(ctx, word, base, blind):
    """The folders `word` names read against `base`, as the shell hands it on: each word its braces expand to
    (brace_words), each of those replaced by the paths its pattern matches (glob_matches), a pattern matching nothing
    kept as written. A word whose braces give more words than brace_words expands, or whose pattern passes one of
    glob_matches' caps, is kept as written and appended to `blind`: the guard cannot tell which folders it names."""
    words = brace_words(word)
    if words is None:
        blind.append(word)
        words = [word]
    folders = []
    for w in words:
        matches = glob_matches(ctx, w, base)
        if isinstance(matches, str):
            blind.append(w)
        folders += [resolve(ctx, m, base) for m in (matches if isinstance(matches, list) and matches else [w])]
    return folders


def scratch_folders(ctx, cwd, c_values, others, swt):
    """The folders R-1 judges for a git command run from `cwd` (None when unknown) with the -C values `c_values` in
    order and the --git-dir, --work-tree, GIT_DIR, GIT_WORK_TREE, GIT_COMMON_DIR, GIT_OBJECT_DIRECTORY and
    GIT_INDEX_FILE values `others` (r1_others), `swt` standing in for an unknown folder: (the folders git runs in,
    every folder it may act on, the values that cannot be expanded). `cwd` comes from check_command, which has already
    expanded a glob or brace pair in a `cd` or `env -C` folder to its one folder (cd_folder), so it is used as given.
    Each -C value, one with a quoted leading ~ both at HOME and as ./~ (tilde_readings), is read against each folder
    the ones before it give, and each of `others` against each folder git runs in, at every folder it expands to
    (_spread); a folder two readings of a -C value give is listed once. A value past brace_words' limit or one of
    glob_matches' caps comes back in the third list, which R-1 takes as a scratch folder. A -C value holding `$` makes
    the folder unknown, and a later one is read against `swt`; one of `others` holding `$` is left out."""
    runs_in, blind = [cwd], []
    for value in c_values:
        runs_in = [None] if "$" in value else list(dict.fromkeys(
            f for base in runs_in for reading in tilde_readings(ctx, value)
            for f in _spread(ctx, reading, base or swt, blind)))
    runs_in = [base or swt for base in runs_in]
    acts_on = [f for o in others if "$" not in o for base in runs_in for f in _spread(ctx, o, base, blind)]
    return runs_in, runs_in + acts_on, blind
