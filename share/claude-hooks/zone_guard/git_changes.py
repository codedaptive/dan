"""git_changes: the paths a Mortar request folder changed itself, read with git (SPEC v5.5 §18's same-request input
rule, for a team whose history is "mr").

The request started at its merge-base with the zone branch `zone/<lane>`; what it changed is its working tree against
that base (committed and uncommitted tracked changes) plus its untracked files. Mortar's join rebases the request onto
the zone, so while the zone branch only moves forward its commits stay below the base and do not count. When the
folder's Mortar record (mortar-folder.json in its git dir) carries a `base`, the base is the newer of that merge-base
and the request's merge-base with `base`, and two that are not in line refuse (None); so a zone branch moved back
below `base` does not make zone commits count. A `base` that is not a 40-hex string naming a commit, or a record that
cannot be read as a JSON object, refuses (None). Named limit: for a record without `base` the base is the merge-base
with the live zone ref alone, so a zone branch moved back, or a zone rewritten onto a new origin under an open folder,
makes zone commits count. A merge commit between the base and HEAD refuses (None); commits copied in by rebase or
cherry-pick are not merges and count as the request's own.
"""
import json
import os
import re
import subprocess
from pathlib import Path

from zone_guard.config import LANE

_GIT_SECONDS = 10   # a pretool hook holds the agent's tool call while git runs, so git gets a bound
_COMMIT = re.compile(r"[0-9a-f]{40}")


def _git(root: Path, *args: str) -> str | None:
    """git's output in root, or None when it exits non-zero. No GIT_* variable of the hook's environment reaches git,
    so a GIT_DIR or GIT_INDEX_FILE there cannot point it at another repository or index."""
    run = subprocess.run(["git", *args], cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                         timeout=_GIT_SECONDS,
                         env={key: value for key, value in os.environ.items() if not key.startswith("GIT_")})
    return run.stdout if run.returncode == 0 else None


def _recorded_base(git_dir: Path) -> tuple[bool, str | None]:
    """(usable, base) from the Mortar record in git_dir: (True, None) when the record has no `base` key, (True, the
    commit) for a 40-hex `base`, and (False, None) when the record is unreadable or not a JSON object, or its `base`
    is anything else (null included)."""
    try:
        record = json.loads((git_dir / "mortar-folder.json").read_text())
    except (OSError, ValueError):   # ValueError: bad JSON or not UTF-8
        return False, None
    if not isinstance(record, dict):
        return False, None
    if "base" not in record:
        return True, None
    base = record["base"]
    return (True, base) if isinstance(base, str) and _COMMIT.fullmatch(base) else (False, None)


def _base(root: Path) -> str | None:
    """The commit root's own changes are read from, or None when a git call exits non-zero, the record or its `base`
    is unusable, or the zone's merge-base and `base`'s are not one above the other."""
    zone_base = _git(root, "merge-base", f"refs/heads/zone/{LANE}", "HEAD")
    git_dir = _git(root, "rev-parse", "--absolute-git-dir")   # the record mortar_request reads
    if zone_base is None or git_dir is None:
        return None
    usable, recorded = _recorded_base(Path(git_dir.strip()))
    if not usable:
        return None
    if recorded is None:
        return zone_base.strip()
    recorded_base = _git(root, "merge-base", recorded, "HEAD")   # fails when `base` names no commit
    if recorded_base is None:
        return None
    # --independent drops the older of two commits in line, so one answer is the higher base; two mean neither holds
    # the other, and no base is safe.
    heads = _git(root, "merge-base", "--independent", zone_base.strip(), recorded_base.strip())
    return heads.split()[0] if heads is not None and len(heads.split()) == 1 else None


def git_changes(root: Path) -> list[str] | None:
    """The repo-relative paths request folder root changed itself, sorted, or None when a git call exits non-zero,
    no base can be picked, or a merge sits between the base and HEAD. A git that cannot start or runs past the
    timeout raises, and the caller refuses."""
    base = _base(root)
    if base is None:
        return None
    merges = _git(root, "rev-list", "--merges", f"{base}..HEAD")
    if merges is None or merges.strip():
        return None
    # --no-relative and a cwd at the folder's top keep the paths repo-relative whatever the user's config says.
    diff = _git(root, "diff", "--name-only", "-z", "--no-renames", "--no-relative", "--no-ext-diff", base, "--")
    untracked = _git(root, "ls-files", "--others", "--exclude-standard", "-z")
    if diff is None or untracked is None:
        return None
    return sorted({path for path in (diff + untracked).split("\0") if path})
