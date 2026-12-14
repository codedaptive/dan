"""Every review finding recorded in a worktree's test guards' state file."""
from pathlib import Path

from dan.model.errors import GitError, ProcessError
from dan.zone._guards_load_strict import _guards_load_strict
from dan.zone.guard_file import GUARD_FILE
from dan.zone.storage import is_dir

_FIELDS = ("where", "severity", "owner", "text", "wo", "kind", "reason")


def _bad_shape(folder, what: str, *, ports) -> ValueError:
    return ValueError(f"{Path(ports.git.git_dir(str(folder))) / GUARD_FILE}: {what}")


def _row_findings(folder, row, *, ports) -> list[dict]:
    if not isinstance(row, dict):
        raise _bad_shape(folder, "a review row is not an object", ports=ports)
    findings = row.get("findings", [])
    if not isinstance(findings, list):
        raise _bad_shape(folder, "a review row's findings is not a list", ports=ports)
    if not all(isinstance(f, dict) for f in findings):
        raise _bad_shape(folder, "a finding is not an object", ports=ports)
    return [{k: f.get(k) for k in _FIELDS} for f in findings]


def review_findings(folder, *, ports) -> list[dict]:
    """Every finding of every recorded review row, in file order.

    Each is {"where", "severity", "owner", "text", "wo", "kind", "reason"}; land's removal hold is to pick those of
    kind "security". [] when the folder is gone or git's English message says it is not a git repository (a
    localized git raises), and when it has no guard file or the file has no "reviews"; a row with no "findings" has
    none. A folder inside a worktree reads that worktree's guard file. Anything else that could hide a finding
    raises rather than reading as none: git missing from PATH, a guard file that cannot be read or parsed, and one
    whose "reviews" is not a list of objects or whose rows' findings are not lists of objects (ValueError naming the
    file).
    """
    if not is_dir(Path(folder), ports=ports):
        return []
    try:
        g = _guards_load_strict(folder, ports=ports)
    except GitError as e:
        if isinstance(e.__cause__, ProcessError) and isinstance(e.__cause__.__cause__, FileNotFoundError):
            raise e.__cause__.__cause__ from e
        # Only git's search finding no repository ("not a git repository (or any of the parent directories)") means
        # no guard file can exist. Any other failure (dubious ownership, a .git file pointing at a missing git dir,
        # which git reports as "gitfile does not point to a valid repository: <path>", or this text in another
        # locale) raises: the folder may hold findings.
        if "not a git repository (or any of the parent directories)" in e.stderr.decode(errors="replace"):
            return []
        raise
    reviews = g.get("reviews", [])
    if not isinstance(reviews, list):
        raise _bad_shape(folder, '"reviews" is not a list', ports=ports)
    return [f for row in reviews for f in _row_findings(folder, row, ports=ports)]
