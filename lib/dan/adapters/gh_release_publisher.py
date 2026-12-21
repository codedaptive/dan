from pathlib import Path

from dan.adapters.gh_run import gh_run
from dan.ports.proc import Proc


class GhReleasePublisher:
    def __init__(self, proc: Proc, binary: str = "gh") -> None:
        self.proc, self.binary = proc, binary

    def clear_prerelease(self, repo: Path, tag: str) -> None:
        gh_run(self.proc, [self.binary, "release", "edit", tag, "--prerelease=false"], repo)
