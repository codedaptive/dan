# codechi:test zit
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.git import GitAdapter
from dan.adapters.proc import ProcAdapter
from dan.fakes.clock import FakeClock
from dan.landing.release.promote import promote
from dan.landing.release.promote_result import PromoteResult
from dan.landing.validation.target import PromotionRefused
from dan.paths.landing import PUBLISHED_FILE
from dan.testing.validation import HotfixTestedStandIn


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


@pytest.fixture
def repo(tmp_path):
    return ReleaseRepo(tmp_path)


@pytest.mark.parametrize("case,tokens", [
    ("no-branches", ()),
    ("missing-candidate", ("candidate",)),
    ("not-commit", ("not-a-commit",)),
    ("not-develop", ("develop",)),
    ("g9-failed", ("validate-run",)),
    ("g9-no-exit", ("validate-run",)),
    ("hotfix-untested", ("hotfix-tested",)),
    ("non-fast-forward", ("fast-forward",)),
    ("wrong-version", ("v1.1.0", "1.1.1", "1.2.0")),
    ("prerelease", ("v1.2.0",)),
    ("after-prerelease", ("v1.2.0", "1.2.1", "1.3.0")),
    ("docs-hold", ("sometimes",)),
])
def test_promote_refuses(repo, case, tokens):
    repo.tag("v1.1.0", repo.base)
    if case in ("non-fast-forward", "not-develop"):
        repo.git.checkout(repo.repo, repo.base, detached=True)
        other = repo.commit("other", {"other": "other"})
        repo.git.checkout(repo.repo, "develop")
        if case == "non-fast-forward":
            repo.branch("candidate", other)
    if case in ("prerelease", "after-prerelease"):
        other = repo.commit("pre-release", {"other": "other"})
        repo.branch("candidate", other)
        repo.tag("v1.2.0", other)
    version = "1.3.0" if case == "wrong-version" else "1.2.0" if case == "prerelease" else "1.1.1"
    target = repo.commit("change", {"package.json": '{"version": "' + version + '"}'})
    repo.validation({"commit": target, "result_ids": [], "exit": 0})
    if case == "no-branches":
        del repo.team.m["branches"]
    if case == "missing-candidate":
        repo.git.update_ref(repo.repo, "refs/heads/candidate", None)
    if case == "not-commit":
        target = "not-a-commit"
    if case == "not-develop":
        target = other
    if case in ("g9-failed", "g9-no-exit"):
        row = {"commit": target, "result_ids": []}
        if case == "g9-failed":
            row["exit"] = 1
        repo.validation(row)
    if case == "docs-hold":
        repo.team.m["land"]["docs_hold"] = "sometimes"
    with pytest.raises(PromotionRefused) as error:
        if case == "hotfix-untested":
            promote(repo.ports, repo.team, target, hotfix=HotfixTestedStandIn(set()))
        else:
            promote(repo.ports, repo.team, target)
    for token in tokens:
        assert token in str(error.value)
    if case == "no-branches":
        assert any(name in str(error.value) for name in ("candidate", "main"))


@pytest.mark.parametrize("case,moved", [
    ("g9-push", True), ("hotfix", True), ("already", False),
    ("first-release", True), ("docs-wait", True),
])
def test_promote_allows(repo, case, moved):
    if case != "first-release":
        repo.tag("v1.1.0", repo.base)
    version = "0.1.0" if case == "first-release" else "1.1.1"
    target = repo.commit("change", {"package.json": '{"version": "' + version + '"}'})
    if case != "hotfix":
        repo.validation({"commit": target, "result_ids": [], "exit": 0})
    if case in ("g9-push", "already"):
        repo.origin()
    if case == "already":
        repo.branch("candidate", target)
    after = target
    if case == "docs-wait":
        repo.team.m["land"]["docs_hold"] = "promote"
        repo.jobs.append({"id": "doc-1", "commit": target, "kind": "docs"})
        repo.clock.call_later(1, repo.jobs.clear)
        after = repo.commit("docs: update", {"docs.txt": "updated"})
    before = target if case == "already" else repo.base
    if case == "hotfix":
        result = promote(repo.ports, repo.team, target, hotfix=HotfixTestedStandIn({target}))
    else:
        result = promote(repo.ports, repo.team, target)
    assert result == PromoteResult(moved, before, after)
    assert repo.git.verified_commit(repo.repo, "candidate") == after
    if case in ("g9-push", "already"):
        assert repo.git.remote_refs(repo.repo, "origin")["refs/heads/candidate"] == (after if moved else repo.base)
    if case == "docs-wait":
        assert repo.clock.monotonic() == 30
        assert len(repo.output) == 1
        assert "doc-1" in repo.output[0]
        assert str(repo.root / "land" / "docs-queue.jsonl") in repo.output[0]
