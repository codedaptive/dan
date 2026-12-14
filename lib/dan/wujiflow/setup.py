"""Initialize a team repository and its hooks."""
from pathlib import Path

from dan.model.errors import JjError

# The test tool's records in a folder's top (SPEC v5.5 §11, step 4): never part of a commit.
_TEST_RECORD = "/.test-record*"


def setup_repo(self, repo, *, base, remote="origin", integration=None, zones=None, root_files=(),
               build_dirs=(), runs_ccjin=True) -> bool:
    """Set repo up for ccwuji and return True if ccwuji wrote its config, False if the same config was there.

    The setup checks ccwuji's version; runs `ccwuji init` with origin base, the integration branch, the remote, each
    zone with its paths (zones maps a zone to its list of paths, taken as given), each root file, each build-output
    folder and the evidence rule; installs ccwuji's guard hooks, with `--chain <folder>` when repo's git config
    codeteam.guardChain names the folder of the repository's own hooks to run under the guard (unset or empty: no
    chain); and adds /.test-record* once to the exclude file git names for repo. ccwuji needs both integration and
    zones: a missing one raises JjError before any process starts. A refusal raises JjError with ccwuji's answer on
    its `answer` (a foreign hook is named in its lines), and nothing after it runs. runs_ccjin is accepted and ignored."""
    repo = Path(repo)
    missing = [name for name, value in (("integration", integration), ("zones", zones)) if not value]
    if missing:
        raise JjError(f"ccwuji init at {repo} needs {' and '.join(missing)}")
    answer = self.wuji.initialize(repo, base, integration, zones, remote=remote,
                                  root_files=tuple(root_files), build_dirs=tuple(build_dirs))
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
    return answer["outcome"] == "written"
