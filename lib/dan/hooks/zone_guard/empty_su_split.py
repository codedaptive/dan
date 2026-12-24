import os


def empty_su_split(split: str | None, prefix: list[str]) -> bool:
    return split == "" and any(os.path.basename(word) in {"sudo", "doas"} for word in prefix)
