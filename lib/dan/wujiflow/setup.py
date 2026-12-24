"""Initialize a team repository and its hooks."""
from pathlib import Path

from dan.model.errors import JjError

# The test tool's records in a folder's top (SPEC v5.5 §11, step 4): never part of a commit.
_TEST_RECORD = "/.test-record*"


def setup_repo(self, repo, *, base, remote="origin", checkpoint_remote: str | None = None, integration=None,
               zones=None, root_files=(), build_dirs=(), runs_ccjin=True, replace: bool = False) -> bool:
    repo = Path(repo)
    missing = [name for name, value in (("integration", integration), ("zones", zones)) if not value]
    if missing:
        raise JjError(f"ccwuji init at {repo} needs {' and '.join(missing)}")
    answer = self.wuji.initialize(repo, base, integration, zones, remote=remote, checkpoint_remote=checkpoint_remote,
                                  root_files=tuple(root_files), build_dirs=tuple(build_dirs), replace=replace)
    try:
        chain = (self.git.config(repo, "codeteam.guardChain") or "").strip()
    except JjError:
        chain = ""
    self.wuji.install_guard(repo, chain)
    exclude = repo / self.git.git_path(repo, "info/exclude")
    text = self.files.read_text(exclude) if self.is_file(exclude) else ""
    if _TEST_RECORD not in text.splitlines():
        self.files.ensure_folder(exclude.parent)
        self.files.write_text(exclude, text + ("\n" if text and not text.endswith("\n") else "") + _TEST_RECORD + "\n")
    return answer["outcome"] in ("written", "replaced")
