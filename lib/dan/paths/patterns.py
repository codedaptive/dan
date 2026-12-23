"""Case-sensitive matching and lane areas shared by walls and ownership checks."""
import fnmatch
from posixpath import basename
from dan.paths.clean_owns import clean_owns


def path_matches(rel: str, pat: str) -> bool:
    """rel is pat, under the folder pat, or matches the glob pat (fnmatchcase: case-sensitive, `*` crosses "/")."""
    return rel == pat or rel.startswith(pat + "/") or fnmatch.fnmatchcase(rel, pat)


def lane_area(entry):
    """A lane's own area from its team.json entry: its zone folder (not "" or ".") and its `owns`."""
    path = str(entry.get("path", "")).strip("/")
    return ([path] if path not in ("", ".") else []) + list(
        clean_owns(str(o) for o in entry.get("owns", []) or []))


def generated_matches(path: str, glob: str) -> bool:
    """path_matches on the full path for a glob with "/", else on the path's file name only."""
    return path_matches(path if "/" in glob else basename(path), glob)
