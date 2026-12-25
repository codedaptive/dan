from dan.hooks.words.shell_value import shell_value


def literal_folder(word: str) -> str | None:
    r"""The folder a cd, env -C or sudo -D word names with no variable known: an escaped `\$` is a literal `$`. None
    when the word still holds a variable or a backtick, a folder the guard cannot know."""
    return shell_value(word, {})
