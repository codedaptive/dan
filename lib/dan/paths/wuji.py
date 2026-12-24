"""Executables used for Wuji folders, including the reads Wuji delegates to Git."""
import os
from collections.abc import Callable

GIT = "/opt/homebrew/bin/git"
CCWUJI_INSTALL = ".local/bin/ccwuji"


def ccwuji_binary(expand: Callable[[str], str], exists: Callable[[str], bool] = os.path.exists) -> str:
    """A relative HOME must never select an executable under the working directory."""
    installed = expand(f"~/{CCWUJI_INSTALL}")
    return installed if os.path.isabs(installed) and exists(installed) else "ccwuji"
