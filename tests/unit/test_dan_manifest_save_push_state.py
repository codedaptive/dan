# codechi:test zut
import pytest

from dan.manifest.save_push_state import save_push_state


@pytest.mark.parametrize("flag,remote,url,on,tokens,prefix", [
    pytest.param(True, "https://example.com/x.git", ..., True, (), None, id="https-remote"),
    pytest.param(True, "ssh://example.com/x.git", ..., True, (), None, id="ssh-remote"),
    pytest.param(True, "git@example.com:x.git", ..., True, (), None, id="scp-remote"),
    pytest.param(True, "/srv/repos/x.git", ..., False, ("/srv/repos/x.git",), "local remote ", id="absolute-remote"),
    pytest.param(True, "../x.git", ..., False, ("../x.git",), "local remote ", id="relative-remote"),
    pytest.param(True, "heads/x.git", ..., True, (), None, id="slash-remote"),
    pytest.param(True, "./x", ..., False, ("./x",), "local remote ", id="dot-remote"),
    pytest.param(True, "~/x", ..., False, ("~/x",), "local remote ", id="home-path-remote"),
    pytest.param(True, "~", ..., False, ("~",), "local remote ", id="home-remote"),
    pytest.param(True, "team/mirror", ..., True, (), None, id="slashed-name-remote"),
    pytest.param(True, "a/b:x", "https://example.com/x.git", True, (), None, id="slash-colon-name-network-url"),
    pytest.param(True, "a/b:x", None, False, ("a/b:x",), "local remote ", id="slash-colon-name-missing-url"),
    pytest.param(True, "a/b:x", ..., True, (), None, id="slash-colon-name-unresolved"),
    pytest.param(True, "../x.git", "https://example.com/x.git", False, ("../x.git",), "local remote ", id="relative-remote-network-url"),
    pytest.param(True, "team/mirror", "", False, ("team/mirror", "url is empty"), "empty remote ", id="slashed-empty-url"),
    pytest.param(True, "team/mirror", "https://example.com/x.git", True, (), None, id="slashed-name-https-url"),
    pytest.param(True, "team/mirror", "ssh://example.com/x.git", True, (), None, id="slashed-name-ssh-url"),
    pytest.param(True, "team/mirror", "git@example.com:x.git", True, (), None, id="slashed-name-scp-url"),
    pytest.param(True, "team/mirror", "/srv/x.git", False, ("team/mirror", "/srv/x.git"), "local remote ", id="slashed-name-absolute-url"),
    pytest.param(True, "team/mirror", "file:///srv/x.git", False, ("team/mirror", "file:///srv/x.git"), "local remote ", id="slashed-name-file-url"),
    pytest.param(True, "file:///srv/repos/x.git", ..., False, ("file:///srv/repos/x.git",), "local remote ", id="file-remote"),
    pytest.param(False, "https://example.com/x.git", ..., False, ("save_push",), None, id="flag-off"),
    pytest.param(True, None, ..., False, ("no remote",), None, id="no-remote"),
    pytest.param(True, "origin", "", False, ("origin", "url is empty"), "empty remote ", id="plain-empty-url"),
    pytest.param(True, "origin", "/srv/repos/x.git", False, ("origin", "/srv/repos/x.git"), "local remote ", id="absolute-url"),
    pytest.param(True, "origin", "file:///srv/repos/x.git", False, ("origin", "file:///srv/repos/x.git"), "local remote ", id="file-url"),
    pytest.param(True, "origin", "../x.git", False, ("origin", "../x.git"), "local remote ", id="relative-url"),
    pytest.param(True, "origin", "https://example.com/x.git", True, (), None, id="https-url"),
    pytest.param(True, "origin", "git@example.com:x.git", True, (), None, id="scp-url"),
    pytest.param(True, "origin", ..., True, (), None, id="no-url"),
    pytest.param(True, "./x", None, False, ("./x",), "local remote ", id="dot-remote-missing-url"),
    pytest.param(True, "/srv/x", None, False, ("/srv/x",), "local remote ", id="absolute-remote-missing-url"),
    pytest.param(True, "origin", None, False, ("origin",), "missing remote ", id="missing-remote-name"),
    pytest.param(True, "team/mirror", None, False, ("team/mirror",), "missing remote ", id="slashed-missing-name"),
])
def test_save_push_state(flag, remote, url, on, tokens, prefix):
    actual, reason = save_push_state(flag, remote) if url is ... else save_push_state(flag, remote, url)
    assert actual is on
    if not on:
        assert all(token in reason for token in tokens)
        if prefix is not None:
            assert reason.startswith(prefix)


@pytest.mark.parametrize("cause,expected", [
    pytest.param("local remote .", (False, "local remote ."), id="dot"),
    pytest.param("local remote /srv/repos/x.git", (False, "local remote /srv/repos/x.git"), id="path"),
    pytest.param("local_only", (False, "no remote"), id="local-only"),
    pytest.param("heads_remote none", (False, "no remote"), id="heads-remote-none"),
])
def test_save_push_state_checkpoint_cause(cause, expected):
    assert save_push_state(True, None, checkpoint_cause=cause) == expected
