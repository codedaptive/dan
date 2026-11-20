"""lane_tail_paths: the path-like words of a failing run's last lines, each in rel_path's spelling.

zone-tool's whole-run guard asks whether a narrower DIR that passed is one the failing run named; comparing whole
words, not substrings, keeps 'zone' from matching 'bin/zone-tool', and rel_path makes absolute and "./" forms match.
"""
import re
from pathlib import Path

from lane_rel_path import rel_path


def tail_paths(lines: list[str], root: Path) -> set[str]:
    """Every word matching [\\w./-]+ in lines, through rel_path."""
    return {rel_path(word, root) for line in lines for word in re.findall(r"[\w./-]+", line)}
