"""Start-of-run cleanliness, judged apart from the code hash's exclusions: (commit, clean)."""
from pathlib import Path

from dan.manifest.reader import team_history
from dan.model.errors import GitError, JjError
from dan.zone.constants import REVIEW_MARK
from dan.zone.exclude_ledger import LEDGER_CLOSED
from dan.zone.read_ledger import LEDGER
from dan.zone.record_path import RECORD


def commit_state(root: Path, *, ports) -> tuple[str | None, bool]:
    """Judge start-of-run cleanliness independently of the code hash's exclusions: (commit, clean).

    The commit is git HEAD; no HEAD gives (None, False). Clean means git status shows no tracked change and git
    ls-files no untracked file. When jj_folder_sparse reads sparse paths (`git sparse-checkout list` in a ccwuji
    folder), jj_seen_changes drops what falls outside them, and untracked cargo-target/ output. The run's own files
    (the test record and names starting .test-record, the ledger and its closed mark, the review mark) and .codegraph/
    never count as untracked, and a tracked file whose name starts .test-record, at any depth, never counts as a
    tracked change."""
    try:
        commit = ports.git.resolve(str(root), "HEAD^{commit}")
    except GitError:
        return None, False
    tracked = list(ports.git.status(str(root), untracked="no"))
    untracked = ports.git.files(str(root), untracked=True)
    try:
        if manifest := ports.env.get("CODETEAM_MANIFEST"):
            path = ports.expand(manifest)
            team_history(ports.files.read_manifest(path), path)
        sparse = ports.wuji_git.sparse_paths(str(root))
    except (JjError, OSError, ValueError):
        pass
    else:
        if sparse != (".",):
            tracked = [p for p in tracked if not ports.rules.git_noise(p, sparse, False)]
            untracked = [p for p in untracked if not ports.rules.git_noise(p, sparse, True)]
    skip = {RECORD, LEDGER, LEDGER_CLOSED, REVIEW_MARK}
    # The CodeGraph server writes .codegraph/.gitignore into every worktree; it is no part of the code (D515).
    return commit, all(_run_record(t) for t in tracked) and not any(
        u and Path(u).name not in skip and not _run_record(u) and Path(u).parts[0] != ".codegraph" for u in untracked)


def _run_record(path: str) -> bool:
    """A file named as a test record (`.test-record*`), at any depth."""
    return Path(path).name.startswith(".test-record")
