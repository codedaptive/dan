"""lane_tail_paths: every word of the lines given (a failing run's last lines, and in whole_rerun_clears its
failing_files too), each in lane_rel_path's spelling.

zone-tool's whole-run guard asks which existing paths under a DIR the failing run named (whole_rerun_clears) and
whether a narrower DIR that passed is one of them (lane_whole_unlocked); comparing whole words, not substrings, keeps
'zone' from matching 'bin/zone-tool', and lane_rel_path makes absolute and "./" forms match.
"""
import re
from pathlib import Path

from lane_rel_path import lane_rel_path


def lane_tail_paths(lines: list[str], root: Path, *, canonical=Path.resolve) -> set[str]:
    """Every word matching [\\w./-]+ in lines, through lane_rel_path."""
    return {lane_rel_path(word, root, canonical=canonical) for line in lines for word in re.findall(r"[\w./-]+", line)}
