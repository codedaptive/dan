# codechi:test zit
import pytest

from dan.adapters.gh_release_builds import GhReleaseBuilds
from dan.adapters.gh_release_publisher import GhReleasePublisher
from dan.model.release_error import ReleaseError
from dan.tests.support import REPO, Gh, gh_proc

SHA = "0123456789abcdef0123456789abcdef01234567"


@pytest.mark.parametrize("runs,fail,expected", [
    pytest.param([("completed", "success", "https://example.test/1")], None,
                 ("passed", "https://example.test/1"), id="passed"),
    pytest.param([], (1, "HTTP 401: Bad credentials\n"), "HTTP 401: Bad credentials", id="gh-fails"),
    pytest.param([], (4, ""), "gh run list exited 4", id="gh-fails-silent"),
    pytest.param([], "absent", "cannot start", id="gh-cannot-start"),
])
def test_release_build(runs, fail, expected):
    gh = None if fail == "absent" else Gh()
    if gh is not None:
        gh.fail = fail
        gh.runs[str(REPO), "Release", SHA] = [
            {"status": status, "conclusion": conclusion, "url": url, "headSha": SHA, "databaseId": number}
            for number, (status, conclusion, url) in enumerate(runs, 1)
        ]
    builds = GhReleaseBuilds(gh_proc(gh), "Release")

    if isinstance(expected, str):
        with pytest.raises(ReleaseError, match=expected):
            builds.release_build(REPO, SHA)
    else:
        answer = builds.release_build(REPO, SHA)
        assert (answer.state, answer.run) == expected
    if gh is not None:
        assert gh.calls == 1


@pytest.mark.parametrize("prerelease,fail,expected", [
    pytest.param(True, None, None, id="prerelease-cleared"),
    pytest.param(False, None, None, id="already-full"),
    pytest.param(None, None, "release not found", id="no-release"),
    pytest.param(True, (1, "HTTP 403: Forbidden\n"), "HTTP 403: Forbidden", id="gh-fails"),
    pytest.param(True, (2, ""), "gh release edit exited 2", id="gh-fails-silent"),
    pytest.param(True, "absent", "cannot start", id="gh-cannot-start"),
])
def test_clear_prerelease(prerelease, fail, expected):
    gh = None if fail == "absent" else Gh()
    if gh is not None:
        gh.fail = fail
        if prerelease is not None:
            gh.releases[str(REPO), "v1.2.0"] = prerelease
        gh.releases[str(REPO), "v1.1.0"] = True
    publisher = GhReleasePublisher(gh_proc(gh))

    if expected is not None:
        with pytest.raises(ReleaseError, match=expected):
            publisher.clear_prerelease(REPO, "v1.2.0")
        return
    assert publisher.clear_prerelease(REPO, "v1.2.0") is None
    assert gh.releases[str(REPO), "v1.2.0"] is False
    assert gh.releases[str(REPO), "v1.1.0"] is True
    assert gh.calls == 1
