import os
from collections.abc import Callable


def local_binary(expand: Callable[[str], str], exists: Callable[[str], bool], name: str) -> str:
    installed = expand(f"~/.local/bin/{name}")
    return installed if os.path.isabs(installed) and exists(installed) else name
