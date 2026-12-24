# codechi:test zit
import pytest

from dan.landing.release.publish import publish
from dan.landing.release.publish_result import PublishResult
from dan.landing.validation.target import PromotionRefused
from dan.model.release_build import ReleaseBuild
from dan.testing.validation import ReleaseBuildsStandIn, ReleasePublisherStandIn, ReleaseRepo


@pytest.fixture
def repo(tmp_path):
    return ReleaseRepo(tmp_path)


@pytest.mark.parametrize("case,tokens", [
    ("missing-main", ("main",)),
    ("non-fast-forward", ("fast-forward",)),
    ("security", ("change-1#1", "2", "src/app.py:42", "land")),
    ("pending", ("pending", "run-17")),
])
def test_publish_refuses(repo, case, tokens):
    target = repo.commit("change", {"package.json": '{"version": "1.1.1"}'})
    repo.branch("candidate", target)
    if case == "missing-main":
        repo.git.update_ref(repo.repo, "refs/heads/main", None)
    if case == "non-fast-forward":
        repo.git.checkout(repo.repo, repo.base, detached=True)
        other = repo.commit("other", {"other": "other"})
        repo.branch("main", other)
    if case == "security":
        repo.published({"commit": target, "change_id": "change-1", "zone": "land", "wos": ["work-1"]})
        repo.findings("change-1", {"id": "change-1#1", "feature": "change-1", "kind": "security",
                                   "state": "open", "severity": 2, "where": "src/app.py:42", "zone": "land"})
    publisher = ReleasePublisherStandIn()
    builds = ReleaseBuildsStandIn({target: ReleaseBuild("pending", "run-17") if case == "pending"
                                   else ReleaseBuild("passed", "run-18")})
    with pytest.raises(PromotionRefused) as error:
        publish(repo.ports, repo.team, builds, publisher)
    for token in tokens:
        assert token in str(error.value)
    assert publisher.cleared == []


@pytest.mark.parametrize("case,moved", [
    ("push", True), ("already", False), ("closed", True), ("non-security", True), ("retry", False),
])
def test_publish_allows(repo, case, moved):
    target = repo.commit("change", {"package.json": '{"version": "1.1.1"}'})
    repo.branch("candidate", target)
    if case in ("push", "already"):
        repo.origin()
    if case == "already":
        repo.branch("main", target)
    if case in ("closed", "non-security"):
        repo.published({"commit": target, "change_id": "change-1", "zone": "land", "wos": ["work-1"]})
        repo.findings("change-1", {"id": "change-1#1", "feature": "change-1",
                                   "kind": "security" if case == "closed" else "spec",
                                   "state": "closed" if case == "closed" else "open",
                                   "severity": 2, "where": "src/app.py:42", "zone": "land"})
    publisher = ReleasePublisherStandIn(failures=1 if case == "retry" else 0)
    builds = ReleaseBuildsStandIn({target: ReleaseBuild("passed", "run-18")})
    if case == "retry":
        with pytest.raises(OSError):
            publish(repo.ports, repo.team, builds, publisher)
        assert publisher.cleared == []
    before = repo.base if moved else target
    assert publish(repo.ports, repo.team, builds, publisher) == PublishResult(moved, before, target, "1.1.1")
    assert repo.git.verified_commit(repo.repo, "main") == target
    assert publisher.cleared == [(repo.repo, "v1.1.1")]
    if case in ("push", "already"):
        assert repo.git.remote_refs(repo.repo, "origin")["refs/heads/main"] == (target if moved else repo.base)
