"""Initialize a team repository and its hooks."""
from pathlib import Path

from dan.model.errors import JjError
from dan.paths.write_excluded import write_excluded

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
    write_excluded(self.files, self.git, repo, [_TEST_RECORD])
    return answer["outcome"] in ("written", "replaced")
