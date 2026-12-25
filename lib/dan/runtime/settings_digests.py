import hashlib
from pathlib import Path


def settings_digests(files, paths: list[str]) -> dict[str, str]:
    """The sha256 of each settings file, links followed, that resolves inside its seat's own git checkout."""
    digests = {}
    for path in paths:
        folder, resolved = Path(path).parent.parent, files.resolve(path)
        if files.exists(folder / ".git") and resolved.is_relative_to(files.resolve(folder)):
            digests[path] = hashlib.sha256(files.read_bytes(resolved)).hexdigest()
    return digests
