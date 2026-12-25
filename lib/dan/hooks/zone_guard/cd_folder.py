from dan.hooks.words.brace_words import brace_words
from dan.hooks.words.glob_matches import glob_matches
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites
from dan.hooks.zone_guard.unknown_folder import unknown_folder
from dan.hooks.zone_guard.unread_tilde import unread_tilde


def cd_folder(ctx, word, base, stay, globs=True):
    if unread_tilde(ctx, word):
        return unknown_folder(ctx, word)
    if not shell_rewrites(word):
        return resolve(ctx, word, base)
    words = brace_words(word)
    if words is None or len(words) > 1:
        return unknown_folder(ctx, word)
    matches = glob_matches(ctx, words[0], base) if globs else words
    if not isinstance(matches, list) or len(matches) > 1:
        return unknown_folder(ctx, word)
    folder = matches and resolve(ctx, matches[0], base)
    return folder if folder and ctx.isdir(folder) else stay
