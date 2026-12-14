"""Executables used for Wuji folders, including the reads Wuji delegates to Git."""
import os
from collections.abc import Callable

GIT = "/opt/homebrew/bin/git"


def ccwuji_binary(expand: Callable[[str], str]) -> str:
    """A relative HOME must never select an executable under the working directory."""
    installed = expand("~/.local/bin/ccwuji")
    return installed if os.path.isabs(installed) else "ccwuji"
