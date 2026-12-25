"""Whether a word of free text begins as a path: with "/", "./", "../" or "~/"."""


def is_path_word(word: str) -> bool:
    return word.startswith(("/", "./", "../", "~/"))
