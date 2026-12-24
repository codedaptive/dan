# codechi:test zut
import pytest

from dan.model.release_build import ReleaseBuild
from dan.testing.validation import HotfixTestedStandIn, ReleaseBuildsStandIn, ReleasePublisherStandIn


@pytest.mark.parametrize("implementation", [HotfixTestedStandIn])
@pytest.mark.parametrize("commit,expected", [("tested", True), ("other", False)])
def test_hotfix_tested_contract(tmp_path, implementation, commit, expected):
    tested = implementation({"tested"})
    assert tested.hotfix_tested(tmp_path, commit) is expected


@pytest.mark.parametrize("implementation", [ReleaseBuildsStandIn])
@pytest.mark.parametrize("commit,expected", [
    ("passed", ReleaseBuild("passed", "run-1")),
    ("pending", ReleaseBuild("pending", "run-2")),
    ("failed", ReleaseBuild("failed", "run-3")),
    ("unknown", ReleaseBuild("none", "")),
])
def test_release_build_contract(tmp_path, implementation, commit, expected):
    builds = implementation({"passed": ReleaseBuild("passed", "run-1"),
                             "pending": ReleaseBuild("pending", "run-2"),
                             "failed": ReleaseBuild("failed", "run-3")})
    assert builds.release_build(tmp_path, commit) == expected


@pytest.mark.parametrize("implementation", [ReleasePublisherStandIn])
@pytest.mark.parametrize("tag", ["v0.1.0", "v1.2.0"])
def test_clear_prerelease_contract(tmp_path, implementation, tag):
    publisher = implementation()
    publisher.clear_prerelease(tmp_path, tag)
    assert publisher.cleared == [(tmp_path, tag)]
