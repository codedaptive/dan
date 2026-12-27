# codechi:test zut
import pytest

from dan.manifest.save_push_state import save_push_state


@pytest.mark.parametrize("flag,remote,url,on,tokens", [
    pytest.param(True, "https://example.com/x.git", ..., True, (), id="https-remote"),
    pytest.param(True, "ssh://example.com/x.git", ..., True, (), id="ssh-remote"),
    pytest.param(True, "git@example.com:x.git", ..., True, (), id="scp-remote"),
    pytest.param(True, "/srv/repos/x.git", ..., False, ("/srv/repos/x.git",), id="absolute-remote"),
    pytest.param(True, "../x.git", ..., False, ("../x.git",), id="relative-remote"),
    pytest.param(True, "heads/x.git", ..., False, ("heads/x.git",), id="slash-remote"),
    pytest.param(True, "./x", ..., False, ("./x",), id="dot-remote"),
    pytest.param(True, "~/x", ..., False, ("~/x",), id="home-path-remote"),
    pytest.param(True, "~", ..., False, ("~",), id="home-remote"),
    pytest.param(True, "team/mirror", ..., False, ("team/mirror",), id="slashed-name-remote"),
    pytest.param(True, "../x.git", "https://example.com/x.git", False, ("../x.git",), id="relative-remote-network-url"),
    pytest.param(True, "team/mirror", "https://example.com/x.git", True, (), id="slashed-name-https-url"),
    pytest.param(True, "team/mirror", "ssh://example.com/x.git", True, (), id="slashed-name-ssh-url"),
    pytest.param(True, "team/mirror", "git@example.com:x.git", True, (), id="slashed-name-scp-url"),
    pytest.param(True, "team/mirror", "/srv/x.git", False, ("team/mirror", "/srv/x.git"), id="slashed-name-absolute-url"),
    pytest.param(True, "team/mirror", "file:///srv/x.git", False, ("team/mirror", "file:///srv/x.git"), id="slashed-name-file-url"),
    pytest.param(True, "file:///srv/repos/x.git", ..., False, ("file:///srv/repos/x.git",), id="file-remote"),
    pytest.param(False, "https://example.com/x.git", ..., False, ("save_push",), id="flag-off"),
    pytest.param(True, None, ..., False, ("no remote",), id="no-remote"),
    pytest.param(True, "origin", "/srv/repos/x.git", False, ("origin", "/srv/repos/x.git"), id="absolute-url"),
    pytest.param(True, "origin", "file:///srv/repos/x.git", False, ("origin", "file:///srv/repos/x.git"), id="file-url"),
    pytest.param(True, "origin", "../x.git", False, ("origin", "../x.git"), id="relative-url"),
    pytest.param(True, "origin", "https://example.com/x.git", True, (), id="https-url"),
    pytest.param(True, "origin", "git@example.com:x.git", True, (), id="scp-url"),
    pytest.param(True, "origin", ..., True, (), id="no-url"),
    pytest.param(True, "origin", None, False, ("origin",), id="missing-remote-name"),
    pytest.param(True, "team/mirror", None, False, ("team/mirror",), id="slashed-missing-name"),
])
def test_save_push_state(flag, remote, url, on, tokens):
    actual, reason = save_push_state(flag, remote) if url is ... else save_push_state(flag, remote, url)
    assert actual is on
    if not on:
        assert all(token in reason for token in tokens)
        if flag and remote is not None:
            assert reason.startswith("missing remote " if url is None else "local remote ")
