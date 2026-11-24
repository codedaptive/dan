"""Every review finding recorded in a worktree's test guards' state file."""
import subprocess
from pathlib import Path

from zone_tool._guards_load import GUARD_FILE
from zone_tool._guards_load_strict import _guards_load_strict
from zone_tool.git_dir import git_dir

_FIELDS = ("where", "severity", "owner", "text", "wo", "kind", "reason")


def _bad_shape(folder, what: str) -> ValueError:
    return ValueError(f"{git_dir(folder) / GUARD_FILE}: {what}")


def _row_findings(folder, row) -> list[dict]:
    if not isinstance(row, dict):
        raise _bad_shape(folder, "a review row is not an object")
    findings = row.get("findings", [])
    if not isinstance(findings, list):
        raise _bad_shape(folder, "a review row's findings is not a list")
    if not all(isinstance(f, dict) for f in findings):
        raise _bad_shape(folder, "a finding is not an object")
    return [{k: f.get(k) for k in _FIELDS} for f in findings]


def review_findings(folder) -> list[dict]:
    """Every finding of every recorded review row, in file order.

    Each is {"where", "severity", "owner", "text", "wo", "kind", "reason"}; land's removal hold is to pick those of
    kind "security". [] when the folder is gone or git's English message says it is not a git repository (a
    localized git raises), and when it has no guard file or the file has no "reviews"; a row with no "findings" has
    none. A folder inside a worktree reads that worktree's guard file. Anything else that could hide a finding
    raises rather than reading as none: git missing from PATH, a guard file that cannot be read or parsed, and one
    whose "reviews" is not a list of objects or whose rows' findings are not lists of objects (ValueError naming the
    file).
    """
    if not Path(folder).is_dir():
        return []
    try:
        g = _guards_load_strict(folder)
    except subprocess.CalledProcessError as e:
        # Only git's search finding no repository ("not a git repository (or any of the parent directories)") means
        # no guard file can exist. Any other failure (dubious ownership, a .git file pointing at a missing git dir,
        # which git reports as "gitfile does not point to a valid repository: <path>", or this text in another
        # locale) raises: the folder may hold findings.
        if "not a git repository (or any of the parent directories)" in (e.stderr or ""):
            return []
        raise
    reviews = g.get("reviews", [])
    if not isinstance(reviews, list):
        raise _bad_shape(folder, '"reviews" is not a list')
    return [f for row in reviews for f in _row_findings(folder, row)]
