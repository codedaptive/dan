# codechi:test zut
import pytest

from dan.manifest.save_push_state import save_push_state


@pytest.mark.parametrize("flag,remote,url,on,tokens", [
    pytest.param(True, "https://example.com/x.git", None, True, (), id="https-remote"),
    pytest.param(True, "ssh://example.com/x.git", None, True, (), id="ssh-remote"),
    pytest.param(True, "git@example.com:x.git", None, True, (), id="scp-remote"),
    pytest.param(True, "/srv/repos/x.git", None, False, ("/srv/repos/x.git",), id="absolute-remote"),
    pytest.param(True, "file:///srv/repos/x.git", None, False, ("file:///srv/repos/x.git",), id="file-remote"),
    pytest.param(False, "https://example.com/x.git", None, False, ("save_push",), id="flag-off"),
    pytest.param(True, None, None, False, ("no remote",), id="no-remote"),
    pytest.param(True, "origin", "/srv/repos/x.git", False, ("origin", "/srv/repos/x.git"), id="absolute-url"),
    pytest.param(True, "origin", "file:///srv/repos/x.git", False, ("origin", "file:///srv/repos/x.git"), id="file-url"),
    pytest.param(True, "origin", "../x.git", False, ("origin", "../x.git"), id="relative-url"),
    pytest.param(True, "origin", "https://example.com/x.git", True, (), id="https-url"),
    pytest.param(True, "origin", "git@example.com:x.git", True, (), id="scp-url"),
    pytest.param(True, "origin", None, True, (), id="no-url"),
])
def test_save_push_state(flag, remote, url, on, tokens):
    actual, reason = save_push_state(flag, remote) if url is None else save_push_state(flag, remote, url)
    assert actual is on
    if not on:
        assert all(token in reason for token in tokens)
        if flag and remote is not None:
            assert reason.startswith("local remote ")
