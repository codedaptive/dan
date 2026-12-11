"""Whether a tracked file is a shell script."""
from pathlib import PurePosixPath

SHELLS = ("sh", "bash", "zsh")


def is_shell(rel: str, text: str) -> bool:
    """A .sh/.bash/.zsh file, or a script whose shebang runs sh, bash or zsh (directly or through env)."""
    if PurePosixPath(rel).suffix.lstrip(".") in SHELLS:
        return True
    first = text.split("\n", 1)[0]
    words = [PurePosixPath(word).name for word in first[2:].split()] if first.startswith("#!") else []
    if words[:1] == ["env"]:
        words = [word for word in words[1:] if not word.startswith("-")]
    return bool(words) and words[0] in SHELLS
