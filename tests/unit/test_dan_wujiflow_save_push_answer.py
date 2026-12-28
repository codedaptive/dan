# codechi:test zut
import pytest

from dan.model.errors import GitError
from dan.wujiflow.save_push_answer import save_push_answer


class _GitRemotes:
    def __init__(self, results):
        self.results = results
        self.calls = []

    def config(self, repo, key, *, overrides=()):
        self.calls.append((repo, key, overrides))
        result = self.results.get(key)
        if isinstance(result, GitError):
            raise result
        return result


@pytest.mark.parametrize("manifest,results,expected_url,expected_on,expected_reason,calls", [
    pytest.param({"heads_remote": "mirror", "v2": {"save_push": False}},
                 {"remote.mirror.url": "https://example.com/x.git"}, None, False, "save_push off", [], id="flag-false"),
    pytest.param({"heads_remote": "mirror", "v2": {}},
                 {"remote.mirror.url": "https://example.com/x.git"}, None, False, "save_push off", [], id="flag-absent"),
    pytest.param({"heads_remote": "mirror", "v2": {"save_push": True}},
                 {"remote.mirror.url": GitError("config failed")}, None, False, "unreadable remote mirror: config failed",
                 [("repo", "remote.mirror.url", ())], id="git-error"),
    pytest.param({"heads_remote": "mirror", "v2": {"save_push": True}},
                 {}, None, False, "missing remote mirror: no such remote",
                 [("repo", "remote.mirror.url", ())], id="missing-remote"),
    pytest.param({"heads_remote": "mirror", "v2": {"save_push": True}},
                 {"remote.mirror.url": ""}, "", False, "empty remote mirror: url is empty",
                 [("repo", "remote.mirror.url", ())], id="empty-url"),
    pytest.param({"heads_remote": "mirror", "v2": {"save_push": True}},
                 {"remote.mirror.url": "git@host:x.git"}, "git@host:x.git", True, "network remote mirror: git@host:x.git",
                 [("repo", "remote.mirror.url", ())], id="ssh-url"),
    pytest.param({"heads_remote": "mirror", "v2": {"save_push": True}},
                 {"remote.mirror.url": "https://example.com/x.git"}, "https://example.com/x.git", True,
                 "network remote mirror: https://example.com/x.git",
                 [("repo", "remote.mirror.url", ())], id="https-url"),
    pytest.param({"heads_remote": "mirror", "v2": {"save_push": True}},
                 {"remote.mirror.url": "/srv/repos/x.git"}, "/srv/repos/x.git", False, "local remote mirror: /srv/repos/x.git",
                 [("repo", "remote.mirror.url", ())], id="local-path-url"),
    pytest.param({"heads_remote": "mirror", "v2": {"save_push": True}},
                 {"remote.mirror.url": "file:///srv/repos/x.git"}, "file:///srv/repos/x.git", False,
                 "local remote mirror: file:///srv/repos/x.git",
                 [("repo", "remote.mirror.url", ())], id="file-url"),
    pytest.param({"heads_remote": "git@example.com:x.git", "v2": {"save_push": True}},
                 {"remote.git@example.com:x.git.url": "/srv/repos/x.git"}, "/srv/repos/x.git", False,
                 "local remote git@example.com:x.git: /srv/repos/x.git",
                 [("repo", "remote.git@example.com:x.git.url", ())], id="colon-named-remote"),
    pytest.param({"heads_remote": "git@example.com:x.git", "v2": {"save_push": True}},
                 {}, None, True, "network remote git@example.com:x.git",
                 [("repo", "remote.git@example.com:x.git.url", ())], id="colon-named-remote-missing"),
    pytest.param({"heads_remote": "git@example.com:x.git", "v2": {"save_push": True}},
                 {"remote.git@example.com:x.git.url": GitError("config failed")}, None, False,
                 "unreadable remote git@example.com:x.git: config failed",
                 [("repo", "remote.git@example.com:x.git.url", ())], id="colon-named-remote-git-error"),
    pytest.param({"heads_remote": ".", "v2": {"save_push": True}},
                 {}, None, False, "local remote .", [("repo", "remote...url", ())], id="dot-heads-remote"),
    pytest.param({"heads_remote": ".", "v2": {"save_push": True}},
                 {"remote...url": "https://example.com/x.git"}, "https://example.com/x.git", True,
                 "network remote .: https://example.com/x.git", [("repo", "remote...url", ())], id="dot-configured-https"),
    pytest.param({"heads_remote": ".", "v2": {"save_push": True}},
                 {"remote...url": "/srv/repos/x.git"}, "/srv/repos/x.git", False,
                 "local remote .: /srv/repos/x.git", [("repo", "remote...url", ())], id="dot-configured-local"),
    pytest.param({"heads_remote": ".", "v2": {"save_push": False}},
                 {"remote...url": "https://example.com/x.git"}, None, False, "save_push off", [], id="dot-heads-remote-flag-off"),
    pytest.param({"heads_remote": "/srv/repos/x.git", "v2": {"save_push": True}},
                 {}, None, False, "local remote /srv/repos/x.git", [("repo", "remote./srv/repos/x.git.url", ())],
                 id="path-heads-remote"),
    pytest.param({"heads_remote": "/srv/repos/x.git", "v2": {"save_push": True}},
                 {"remote./srv/repos/x.git.url": "https://example.com/x.git"}, "https://example.com/x.git", True,
                 "network remote /srv/repos/x.git: https://example.com/x.git",
                 [("repo", "remote./srv/repos/x.git.url", ())], id="path-configured-https"),
    pytest.param({"heads_remote": "team/mirror", "v2": {"save_push": True}},
                 {"remote.team/mirror.url": "https://example.com/x.git"}, "https://example.com/x.git", True,
                 "network remote team/mirror: https://example.com/x.git",
                 [("repo", "remote.team/mirror.url", ())], id="slash-named-remote"),
    pytest.param({"heads_remote": "  mirror  ", "v2": {"save_push": True}},
                 {"remote.mirror.url": "https://example.com/x.git"}, "https://example.com/x.git", True,
                 "network remote mirror: https://example.com/x.git",
                 [("repo", "remote.mirror.url", ())], id="stripped-heads-remote"),
    pytest.param({"v2": {"save_push": True}},
                 {"remote.origin.url": "https://example.com/x.git"}, "https://example.com/x.git", True,
                 "network remote origin: https://example.com/x.git",
                 [("repo", "remote.origin.url", ())], id="default-origin"),
    pytest.param({"local_only": True, "heads_remote": "mirror", "v2": {"save_push": True}},
                 {"remote.mirror.url": "https://example.com/x.git"}, None, False, "no remote", [], id="local-only"),
    pytest.param({"heads_remote": "none", "v2": {"save_push": True}},
                 {"remote.none.url": "https://example.com/x.git"}, None, False, "no remote", [], id="heads-remote-none"),
])
def test_save_push_answer(manifest, results, expected_url, expected_on, expected_reason, calls):
    git = _GitRemotes(results)
    answer = save_push_answer(git, "repo", manifest)
    assert answer == (expected_url, expected_on, expected_reason)
    assert answer[1] is expected_on
    assert git.calls == calls
