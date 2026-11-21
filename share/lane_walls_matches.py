"""lane_walls_matches: the path helpers lane_walls' Walls and refused_by share: _norm, _matches and _area.

lane_walls loads this file by path and binds the three names on itself; the other pieces read them as host._matches
and so on, never by import.
"""
import fnmatch
import re


def _norm(name):
    return re.sub(r"[^A-Z0-9]", "", name.upper())


def _matches(rel, pat):
    """rel is pat, under the folder pat, or matches the glob pat (case-sensitive)."""
    return rel == pat or rel.startswith(pat + "/") or fnmatch.fnmatchcase(rel, pat)


def _area(entry):
    """A lane's own area from its team.json entry: its zone folder (not "" or ".") and its `owns`."""
    path = str(entry.get("path", "")).strip("/")
    return ([path] if path not in ("", ".") else []) + [str(o).strip("/") for o in entry.get("owns", []) or []]
