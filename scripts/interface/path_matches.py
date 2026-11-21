"""Whether a manifest pattern covers a repo path, by the walls' rule."""
import fnmatch


def path_matches(rel: str, pat: str) -> bool:
    """rel is pat, is under the folder pat, or matches the glob pat (fnmatchcase, so `*` crosses "/"). The same
    rule as share/lane_walls.py's private _matches, which the shared lane owns."""
    return rel == pat or rel.startswith(pat + "/") or fnmatch.fnmatchcase(rel, pat)
