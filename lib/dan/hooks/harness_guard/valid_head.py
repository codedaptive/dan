import re
from pathlib import Path

from dan.ports.files import Files


def valid_head(files: Files, git_dir: Path) -> bool:
    return re.fullmatch(
        rb"(?:ref: refs/[^\s\0]+|[0-9a-fA-F]{40}(?:[0-9a-fA-F]{24})?)\n?",
        files.read_bytes(git_dir / "HEAD"),
    ) is not None
