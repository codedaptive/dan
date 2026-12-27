# codechi:test zut
import pytest

from dan.model.errors import GitError
from dan.wujiflow.save_push_switched import save_push_switched


class _GitRemotes:
    def __init__(self, result):
        self.result = result
        self.calls = []

    def config(self, repo, key, *, overrides=()):
        self.calls.append((repo, key, overrides))
        if isinstance(self.result, GitError):
            raise self.result
        return {"remote.mirror.url": self.result, "remote.team/mirror.url": self.result}.get(key)


@pytest.mark.parametrize("manifest,result,expected,calls", [
    pytest.param({"heads_remote": "mirror", "v2": {"save_push": False}},
                 "https://example.com/x.git", False, [], id="flag-false"),
    pytest.param({"heads_remote": "mirror", "v2": {}},
                 "https://example.com/x.git", False, [], id="flag-absent"),
    pytest.param({"heads_remote": "mirror", "v2": {"save_push": True}},
                 GitError("config failed"), False, [("repo", "remote.mirror.url", ())], id="git-error"),
    pytest.param({"heads_remote": "mirror", "v2": {"save_push": True}},
                 None, False, [("repo", "remote.mirror.url", ())], id="missing-remote"),
    pytest.param({"heads_remote": "mirror", "v2": {"save_push": True}},
                 "https://example.com/x.git", True, [("repo", "remote.mirror.url", ())], id="network-url"),
    pytest.param({"heads_remote": "team/mirror", "v2": {"save_push": True}},
                 "https://example.com/x.git", True, [("repo", "remote.team/mirror.url", ())], id="slashed-name-network-url"),
    pytest.param({"heads_remote": "mirror", "v2": {"save_push": True}},
                 "/srv/repos/x.git", False, [("repo", "remote.mirror.url", ())], id="local-path-url"),
    pytest.param({"heads_remote": "mirror", "v2": {"save_push": True}},
                 "file:///srv/repos/x.git", False, [("repo", "remote.mirror.url", ())], id="file-url"),
])
def test_save_push_switched(manifest, result, expected, calls):
    git = _GitRemotes(result)
    assert save_push_switched(git, "repo", manifest) is expected
    assert git.calls == calls
