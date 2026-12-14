from dan.hooks.words.brace_words import brace_words
from dan.hooks.words.real_path import RealPath
from dan.hooks.words.shell_value import shell_value


def unknown(word):
    """Whether the guard cannot know the expanded `word` or folder: it still holds `$` or a backtick (shell_value), or
    braces that brace_words expands (the word is not its own expansion): too many words, which prefix_readings keeps
    as written, or the several dirs of a cd that folder_step carries as one brace group, a cd the guard cannot place.
    A RealPath (a folder resolve() gave, such as a cd to a quoted or escaped `/out/c$d` or `/out/a{b,c}`) is known:
    what it holds is its name. A pattern (*, ? or [) is known: placed() reads it as the files it matches."""
    return not isinstance(word, RealPath) and (shell_value(word, {}) is None or brace_words(word) != [word])
