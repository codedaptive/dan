"""Start-of-run cleanliness, judged apart from the code hash's exclusions: (commit, clean)."""
import os
import subprocess
from pathlib import Path

from codeteam_jj_folder_sparse import jj_folder_sparse
from codeteam_jj_seen_changes import jj_seen_changes

from zone_tool.cmd_comment_review_due import REVIEW_MARK
from zone_tool.exclude_ledger import LEDGER_CLOSED
from zone_tool.git import git
from zone_tool.read_ledger import LEDGER
from zone_tool.record_path import RECORD


def commit_state(root: Path) -> tuple[str | None, bool]:
    """Judge start-of-run cleanliness independently of the code hash's exclusions: (commit, clean).

    The commit is git HEAD; no HEAD gives (None, False). Clean means git status shows no tracked change and git
    ls-files no untracked file. When jj_folder_sparse reads sparse paths (`git sparse-checkout list` in a ccwuji
    folder), jj_seen_changes drops what falls outside them, and untracked cargo-target/ output. The run's own files
    (the test record and names starting .test-record, the ledger and its closed mark, the review mark) and .codegraph/
    never count as untracked, and a tracked file whose name starts .test-record, at any depth, never counts as a
    tracked change."""
    try:
        commit = git("rev-parse", "--verify", "HEAD^{commit}", cwd=root).strip()
    except subprocess.CalledProcessError:
        return None, False
    # -z keeps each path whole after the 3-char status; jj_seen_changes reads status the same way for a sparse folder.
    tracked = [token[3:] for token in git(
        "status", "--porcelain", "-z", "--no-renames", "--untracked-files=no", cwd=root).split("\0") if token]
    untracked = git("ls-files", "--others", "--exclude-standard", "-z", cwd=root).split("\0")
    sparse = jj_folder_sparse(root, os.environ)
    if sparse is not None:
        tracked, untracked = jj_seen_changes(root, sparse, untracked, git)
    skip = {RECORD, LEDGER, LEDGER_CLOSED, REVIEW_MARK}
    # The CodeGraph server writes .codegraph/.gitignore into every worktree; it is no part of the code (D515).
    return commit, all(_run_record(t) for t in tracked) and not any(
        u and Path(u).name not in skip and not _run_record(u) and Path(u).parts[0] != ".codegraph" for u in untracked)


def _run_record(path: str) -> bool:
    """A file named as a test record (`.test-record*`), at any depth."""
    return Path(path).name.startswith(".test-record")
