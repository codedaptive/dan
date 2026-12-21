import json
from pathlib import Path

from dan.adapters.gh_run import gh_run
from dan.model.release_build import ReleaseBuild
from dan.ports.proc import Proc


class GhReleaseBuilds:
    def __init__(self, proc: Proc, workflow: str, binary: str = "gh") -> None:
        self.proc, self.workflow, self.binary = proc, workflow, binary

    def release_build(self, repo: Path, commit: str) -> ReleaseBuild:
        words = [
            self.binary, "run", "list", "-w", self.workflow, "-e", "push", "-c", commit,
            "--json", "conclusion,databaseId,headSha,status,url", "-L", "20",
        ]
        rows = json.loads(gh_run(self.proc, words, repo).text())
        if not rows:
            return ReleaseBuild("none", "")
        newest = rows[0]
        if newest["status"] != "completed":
            return ReleaseBuild("pending", newest["url"])
        return ReleaseBuild("passed" if newest["conclusion"] == "success" else "failed", newest["url"])
