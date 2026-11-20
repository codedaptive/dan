"""lane_tail_paths: the path-like words of a failing run's last lines, each in lane_rel_path's spelling.

zone-tool's whole-run guard asks whether a narrower DIR that passed is one the failing run named; comparing whole
words, not substrings, keeps 'zone' from matching 'bin/zone-tool', and lane_rel_path makes absolute and "./" forms
match.
"""
import re
from pathlib import Path

from lane_rel_path import lane_rel_path


def lane_tail_paths(lines: list[str], root: Path) -> set[str]:
    """Every word matching [\\w./-]+ in lines, through lane_rel_path."""
    return {lane_rel_path(word, root) for line in lines for word in re.findall(r"[\w./-]+", line)}
