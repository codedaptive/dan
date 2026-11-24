from brace_words import brace_words
from shell_value import shell_value


def unknown(word):
    """Whether the guard cannot know the expanded `word` or folder: it still holds `$` or a backtick (shell_value), or
    braces that expand to more than one word (brace_words): too many to expand, which prefix_readings keeps as
    written, or the dirs of a cd that part_folders carries as written, a cd the shell refuses."""
    return shell_value(word, {}) is None or brace_words(word) != [word]
