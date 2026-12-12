"""Refuse filters on whole-zone Jin checks."""
import os
from pathlib import Path
import sys

from zone_tool.ccjin_command_run import narrowing_words
from zone_tool.is_zone_target import is_zone_target


def narrowed_zone_refused(root: Path, target: str) -> bool:
    if not narrowing_words() or (root / target).is_file() or not is_zone_target(os.environ, root, target):
        return False
    print(f"test-one: {target}: its checks run whole and ignore the filter; "
          "give a file or sub-folder of it as DIR to narrow the run", file=sys.stderr)
    return True
