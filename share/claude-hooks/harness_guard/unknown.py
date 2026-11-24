from brace_words import brace_words
from shell_value import shell_value


def unknown(word):
    """Whether the guard cannot know the expanded `word` or folder: it still holds `$` or a backtick (shell_value), or
    braces that brace_words expands (the word is not its own expansion): too many words, which prefix_readings keeps
    as written, or the several dirs of a cd that part_folders carries as one brace group, a cd the guard cannot place.
    A pattern (*, ? or [) is known: placed() reads it as the files it matches."""
    return shell_value(word, {}) is None or brace_words(word) != [word]
