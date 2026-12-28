def unplaced_word(word: str) -> bool:
    if word.startswith("~"):
        if word != "~" and not word.startswith("~/"):
            return True
        if any(c in word for c in "()^#"):
            return True
    return any(c in word for c in "$`*?[{")
