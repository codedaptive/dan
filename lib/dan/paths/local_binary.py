import os
from collections.abc import Callable


def local_binary(expand: Callable[[str], str], name: str) -> str:
    installed = expand(f"~/.local/bin/{name}")
    return installed if os.path.isabs(installed) else name
