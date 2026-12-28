from collections.abc import Callable

from dan.hooks.words.brace_words import brace_words


def expanded_words(words: list[str], over_limit: Callable[[list[str]], None]) -> list[list[str]]:
    bash, zsh = [], []
    for word in words:
        choices = brace_words(word)
        if choices is None:
            over_limit(bash)
            choices = [word]
        bash.extend(choice for choice in choices if choice or not word)
        zsh.extend(choices)
    return [bash] if bash == zsh else [bash, zsh]
