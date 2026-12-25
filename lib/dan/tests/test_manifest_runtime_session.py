# codechi:test zut
import pytest

from dan.manifest.checkpoint_remote import checkpoint_remote
from dan.manifest.runtime import runtime_settings
from dan.model.errors import ManifestError


@pytest.mark.parametrize("cfg,expected", [
    pytest.param({}, "codeteam", id="default"),
    pytest.param({"herdr_session": "other-session"}, "other-session", id="explicit-kept"),
])
def test_runtime_settings_herdr_session(cfg, expected):
    assert runtime_settings(cfg, "1h")["herdr_session"] == expected


@pytest.mark.parametrize("cfg,checkpoint_remote,expected", [
    pytest.param({"save_push": True}, "origin", True, id="save-push-set-remote"),
    pytest.param({"save_push": True}, None, False, id="save-push-set-no-remote"),
    pytest.param({}, "origin", False, id="save-push-unset"),
    pytest.param({"save_push": "yes"}, "origin", ManifestError, id="save-push-bad"),
])
def test_runtime_settings_save_push(cfg, checkpoint_remote, expected):
    if expected is ManifestError:
        with pytest.raises(ManifestError):
            runtime_settings(cfg, "1h", checkpoint_remote=checkpoint_remote)
    else:
        assert runtime_settings(cfg, "1h", checkpoint_remote=checkpoint_remote)["save_push"] is expected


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


@pytest.mark.parametrize("manifest", [
    pytest.param({"local_only": True, "heads_remote": "mirror"}, id="save-push-local-only"),
    pytest.param({"heads_remote": "none"}, id="save-push-heads-remote-none"),
])
def test_runtime_settings_save_push_from_manifest(manifest):
    settings = runtime_settings({"save_push": True}, "1h", checkpoint_remote=checkpoint_remote(manifest))
    assert settings["save_push"] is False
