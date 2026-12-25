from dan.hooks.words.brace_words import brace_words
from dan.hooks.words.glob_matches import glob_matches
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites
from dan.hooks.zone_guard.unknown_folder import unknown_folder


def cd_folder(ctx, word, base, stay, globs=True):
    """The folder a cd, pushd, env -C or sudo -D into the shell word `word` (its value, an escaped dollar already a
    literal `$`; a word holding a variable or backtick its callers take as the unknown folder), read against `base`,
    runs in; `stay` is the folder the shell stays in when that cd fails. A word the shell does not rewrite (shell_rewrites) is resolved as written. Else it is expanded as
    the shell expands it: its braces (brace_words), then each word's pattern (glob_matches), unless `globs` is false
    (behind noglob, which turns globbing off and leaves braces on). Braces giving several words, or a pattern
    matching several paths, leave the folder unknown (unknown_folder: refused in a lane session, else None), as does
    a word past brace_words' limit or one of glob_matches' caps. A word that expands to itself is resolved as written,
    whether or not it exists yet. One word matching one folder gives that real folder; no match, or one that is not a
    folder, gives `stay`, as the shell's cd fails there."""
    if not shell_rewrites(word):
        return resolve(ctx, word, base)
    words = brace_words(word)
    if words is None or len(words) > 1:
        return unknown_folder(ctx, word)
    matches = glob_matches(ctx, words[0], base) if globs else words
    if not isinstance(matches, list) or len(matches) > 1:
        return unknown_folder(ctx, word)
    if matches == [word]:
        return resolve(ctx, word, base)
    folder = matches and resolve(ctx, matches[0], base)
    return folder if folder and ctx.isdir(folder) else stay
