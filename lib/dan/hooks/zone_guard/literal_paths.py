from dan.hooks.words.brace_words import brace_words
from dan.hooks.words.glob_matches import glob_matches
from dan.hooks.zone_guard.expand_target import expand_target


def literal_paths(ctx, word, cwd):
    """The paths the shell word `word` names read with its braces kept, for a word whose braces expand (brace_words
    gives more than the word itself); [] for any other word. The guard's words have lost their quotes (tokens.py), so
    a quoted `'{a,b}/f'` cannot be told from an unquoted one: both readings are judged, and this is the quoted one.
    HOME and CODETEAM_* are expanded (expand_target); a word with a `$` still unknown gives [], since its expanded
    words hold that `$` too and write_target refuses them. A pattern gives each file it matches, or the word as
    written when it matches none or passes a glob_matches cap: a folder literally named `{a,b}` is rare, so this
    reading never refuses a word for what it fails to match."""
    if brace_words(word) in (None, [word]):
        return []
    known = expand_target(ctx, word)
    if known is None:
        return []
    matches = glob_matches(ctx, known, cwd)
    return matches if isinstance(matches, list) and matches else [known]
