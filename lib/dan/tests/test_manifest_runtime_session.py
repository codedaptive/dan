# codechi:test zut
from dataclasses import replace

import pytest

import dan.manifest.runtime as runtime
from dan.manifest.checkpoint_remote import checkpoint_remote
from dan.manifest.checkpoint_remote_reason import checkpoint_remote_reason
from dan.manifest.runtime import runtime_settings
from dan.model.errors import ManifestError
from dan.model.new_stored_names import NEW_STORED


@pytest.mark.parametrize("cfg,expected", [
    pytest.param({}, "new-session", id="default"),
    pytest.param({"herdr_session": "other-session"}, "other-session", id="explicit-kept"),
])
def test_runtime_settings_herdr_session(cfg, expected, monkeypatch):
    monkeypatch.setattr(runtime, "NEW_STORED", replace(NEW_STORED, session="new-session"), raising=False)
    assert runtime_settings(cfg, "1h")["herdr_session"] == expected


@pytest.mark.parametrize("cfg,checkpoint_remote,checkpoint_url,expected,reason", [
    pytest.param({"save_push": True}, "origin", ..., True, None, id="save-push-set-remote"),
    pytest.param({"save_push": True}, None, ..., False, None, id="save-push-set-no-remote"),
    pytest.param({}, "origin", ..., False, None, id="save-push-unset"),
    pytest.param({"save_push": "yes"}, "origin", ..., ManifestError, None, id="save-push-bad"),
    pytest.param({"save_push": True}, "https://example.com/x.git", ..., True, None, id="https-remote"),
    pytest.param({"save_push": True}, "ssh://example.com/x.git", ..., True, None, id="ssh-remote"),
    pytest.param({"save_push": True}, "/srv/repos/x.git", ..., False,
                 "local remote /srv/repos/x.git: /srv/repos/x.git", id="absolute-remote"),
    pytest.param({"save_push": True}, "file:///srv/repos/x.git", ..., False, None, id="file-remote"),
    pytest.param({"save_push": False}, "https://example.com/x.git", ..., False, None, id="flag-off-https"),
    pytest.param({"save_push": True}, "origin", "/srv/repos/x.git", False, None, id="absolute-url"),
    pytest.param({"save_push": True}, "origin", "https://example.com/x.git", True, None, id="https-url"),
    pytest.param({"save_push": True}, "origin", None, False,
                 "missing remote origin: no such remote", id="missing-remote-name"),
])
def test_runtime_settings_save_push(cfg, checkpoint_remote, checkpoint_url, expected, reason):
    kwargs = {"checkpoint_remote": checkpoint_remote}
    if checkpoint_url is not ...:
        kwargs["checkpoint_url"] = checkpoint_url
    if expected is ManifestError:
        with pytest.raises(ManifestError):
            runtime_settings(cfg, "1h", **kwargs)
    else:
        settings = runtime_settings(cfg, "1h", **kwargs)
        assert settings["save_push"] is expected
        if reason is not None:
            assert settings["save_push_reason"] == reason


@pytest.mark.parametrize("cause,reason", [
    pytest.param("local remote .", "local remote .", id="dot"),
    pytest.param("local remote /srv/repos/x.git", "local remote /srv/repos/x.git", id="path"),
])
def test_runtime_settings_save_push_checkpoint_cause(cause, reason):
    settings = runtime_settings({"save_push": True}, "1h", checkpoint_remote=None, checkpoint_cause=cause)
    assert settings["save_push"] is False
    assert settings["save_push_reason"] == reason


@pytest.mark.parametrize("cfg", [
    pytest.param("x", id="string"),
    pytest.param(5, id="number"),
    pytest.param(True, id="bool"),
    pytest.param(["herdr_session"], id="array"),
])
def test_runtime_settings_v2_not_table(cfg):
    with pytest.raises(ManifestError):
        runtime_settings(cfg, "1h")


@pytest.mark.parametrize("manifest,expected", [
    pytest.param({}, "origin", id="unset"),
    pytest.param({"heads_remote": "mirror"}, "mirror", id="named"),
    pytest.param({"heads_remote": "none"}, None, id="none"),
    pytest.param({"local_only": True, "heads_remote": "mirror"}, None, id="local-only"),
])
def test_checkpoint_remote(manifest, expected):
    assert checkpoint_remote(manifest) == expected


@pytest.mark.parametrize("manifest,expected", [
    pytest.param({}, ("origin", None), id="unset"),
    pytest.param({"heads_remote": "mirror"}, ("mirror", None), id="named"),
    pytest.param({"heads_remote": "none"}, (None, "heads_remote none"), id="heads-remote-none"),
    pytest.param({"local_only": True, "heads_remote": "mirror"}, (None, "local_only"), id="local-only"),
    pytest.param({"local_only": True, "heads_remote": "none"}, (None, "local_only"), id="local-only-and-none"),
    pytest.param({"heads_remote": "/srv/repos/x.git"}, (None, "local remote /srv/repos/x.git"), id="absolute-path"),
    pytest.param({"heads_remote": "../x.git"}, (None, "local remote ../x.git"), id="relative-path"),
    pytest.param({"heads_remote": "./x"}, (None, "local remote ./x"), id="dot-path"),
    pytest.param({"heads_remote": "~/x"}, (None, "local remote ~/x"), id="home-path"),
    pytest.param({"heads_remote": "~"}, (None, "local remote ~"), id="home"),
    pytest.param({"heads_remote": "file:///srv/repos/x.git"}, (None, "local remote file:///srv/repos/x.git"), id="file-url"),
    pytest.param({"heads_remote": "nosuch"}, ("nosuch", None), id="missing-name"),
    pytest.param({"heads_remote": "https://example.com/x.git"}, ("https://example.com/x.git", None), id="network-url"),
])
def test_checkpoint_remote_reason(manifest, expected):
    assert checkpoint_remote_reason(manifest) == expected


@pytest.mark.parametrize("manifest", [
    pytest.param({"local_only": True, "heads_remote": "mirror"}, id="save-push-local-only"),
    pytest.param({"heads_remote": "none"}, id="save-push-heads-remote-none"),
])
def test_runtime_settings_save_push_from_manifest(manifest):
    settings = runtime_settings({"save_push": True}, "1h", checkpoint_remote=checkpoint_remote(manifest))
    assert settings["save_push"] is False
