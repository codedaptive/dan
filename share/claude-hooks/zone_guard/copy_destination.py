import os


def copy_destination(cmd: str, words: list[str]) -> str | None:
    if not words:
        return None
    if cmd == "ln" and len(words) == 1:
        return os.path.basename(words[0].rstrip("/")) or words[0]
    return words[-1]
