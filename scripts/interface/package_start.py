"""The package folder a relative import's dots lead to, from the importing file's repo path."""
from pathlib import PurePosixPath


def package_start(rel: str, level: int) -> str:
    """One dot is the file's own folder; each more dot is one folder up."""
    folder = PurePosixPath(rel).parent
    for _ in range(level - 1):
        folder = folder.parent
    return folder.as_posix()
