"""Isolated landing validation inputs over the shared fakes."""
import json
import os
import sys
from functools import partial
from itertools import count
from pathlib import Path
from types import SimpleNamespace

from dan.adapters.files import LocalFiles
from dan.adapters.git import GitAdapter
from dan.adapters.proc import ProcAdapter
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.model.release_build import ReleaseBuild
from dan.paths.landing import PUBLISHED_FILE
from dan.testing.landing_folders import refuse


def validation_inputs(**jobs):
    """Only the sibling jobs relevant to the rule under test are supplied."""
    clock = FakeClock()
    root = Path("/checkout")
    home = Path("/home/user")
    files = FakeFiles(root, home, clock=clock, home=home)
    return SimpleNamespace(emit=print, stderr=lambda: sys.stderr, environment=dict, die=refuse, clock=clock, files=files, proc=FakeProc(clock, files=files), home=home,
                           stdout=print, diagnostic=partial(print, file=sys.stderr),
                           root=root, stage_sequence=count(), reservation_said=set(), pid=42, uid=501,
                           own=str(root / "bin/codeteam-own"), **jobs)


class HotfixTestedStandIn:
    def __init__(self, tested: set[str]):
        self.tested = tested

    def hotfix_tested(self, repo: Path, commit: str) -> bool:
        return commit in self.tested


class ReleaseBuildsStandIn:
    def __init__(self, builds: dict[str, ReleaseBuild]):
        self.builds = builds

    def release_build(self, repo: Path, commit: str) -> ReleaseBuild:
        return self.builds.get(commit, ReleaseBuild("none", ""))


class ReleasePublisherStandIn:
    def __init__(self, failures: int = 0) -> None:
        self.cleared: list[tuple[Path, str]] = []
        self.failures = failures

    def clear_prerelease(self, repo: Path, tag: str) -> None:
        if self.failures:
            self.failures -= 1
            raise OSError(f"clearing {tag} failed")
        self.cleared.append((repo, tag))


class ReleaseRepo:
    def __init__(self, tmp_path: Path):
        self.repo = tmp_path / "repo"
        self.repo.mkdir()
        self.root = tmp_path / "team"
        self.root.mkdir()
        self.land = self.root / "land"
        self.land.mkdir()
        self.proc = ProcAdapter()
        env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
                   GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid",
                   GIT_AUTHOR_DATE="2001-01-01T00:00:00+0000", GIT_COMMITTER_DATE="2001-01-01T00:00:00+0000",
                   GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        self.git = GitAdapter(self.proc, LocalFiles(), env=env, history=True)
        self.run("init", "-q", "-b", "develop")
        self.base = self.commit("base", {"README": "base"})
        self.branch("main", self.base)
        self.branch("candidate", self.base)
        self.output = []
        self.jobs = []
        self.clock = FakeClock()
        self.ports = SimpleNamespace(git_history=self.git, files=LocalFiles(), clock=self.clock,
                                     output=self.output.append, docs_queue=lambda: self)
        self.team = SimpleNamespace(repo=self.repo, root=self.root, dir=self.land, v55=True,
                                    m={"base": "develop", "branches": {"candidate": "candidate", "main": "main"},
                                       "land": {"jin": 2}})

    def run(self, *args: str) -> str:
        result = self.proc.run(["git", "-C", str(self.repo), *args], env=self.git.env)
        assert result.returncode == 0, result.error_text()
        return result.text().strip()

    def commit(self, message: str, files: dict[str, str]) -> str:
        for name, content in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        self.git.stage(self.repo)
        return self.git.commit(self.repo, message, allow_empty=True)

    def branch(self, name: str, commit: str) -> None:
        self.git.update_ref(self.repo, f"refs/heads/{name}", commit)

    def tag(self, name: str, commit: str) -> None:
        self.git.update_ref(self.repo, f"refs/tags/{name}", commit)

    def origin(self) -> None:
        remote = self.repo.parent / "origin.git"
        self.run("init", "-q", "--bare", str(remote))
        self.run("remote", "add", "origin", str(remote))
        for branch in ("main", "candidate", "develop"):
            self.git.push_ref(self.repo, "origin", f"refs/heads/{branch}", f"refs/heads/{branch}")

    def validation(self, *rows: dict) -> None:
        (self.land / "validation-results.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))

    def published(self, *rows: dict) -> None:
        (self.land / PUBLISHED_FILE).write_text("".join(json.dumps(row) + "\n" for row in rows))

    def findings(self, feature: str, *rows: dict) -> None:
        path = self.land / "findings" / f"{feature}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rows))

    def pending_docs_jobs(self, root: Path) -> list[dict]:
        assert root == self.root
        return self.jobs
