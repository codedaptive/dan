"""Refuse filters on whole-zone Jin checks."""
import sys
from pathlib import Path

from dan.zone.ccjin_command_run import narrowing_words
from dan.zone.is_zone_target import is_zone_target
from dan.zone.storage import is_file


def narrowed_zone_refused(root: Path, target: str, *, ports) -> bool:
    if not narrowing_words(ports=ports) or is_file(root / target, ports=ports) or not is_zone_target(ports.env, root, target, ports=ports):
        return False
    print(f"test-one: {target}: its checks run whole and ignore the filter; "
          "give a file or sub-folder of it as DIR to narrow the run", file=sys.stderr)
    return True
