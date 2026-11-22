"""lane_path_matches: the walls' path-match rule.

Public so other lanes import it with share on sys.path (`from lane_path_matches import path_matches`). lane_walls
loads this file by path and binds path_matches as its `_matches`, which Walls and refused_by read through host.
Pure stdlib.
"""
import fnmatch


def path_matches(rel: str, pat: str) -> bool:
    """rel is pat, under the folder pat, or matches the glob pat (fnmatchcase: case-sensitive, `*` crosses "/")."""
    return rel == pat or rel.startswith(pat + "/") or fnmatch.fnmatchcase(rel, pat)
