"""lane_walls_matches: lane_walls' _matches, the path match Walls and refused_by share.

lane_walls loads this file by path and binds _matches on itself; the other pieces read it as host._matches, never by
import.
"""
import fnmatch


def _matches(rel, pat):
    """rel is pat, under the folder pat, or matches the glob pat (case-sensitive)."""
    return rel == pat or rel.startswith(pat + "/") or fnmatch.fnmatchcase(rel, pat)
