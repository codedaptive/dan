# codechi:test zut
import pytest

from dan.manifest.checkpoint_url_key import checkpoint_url_key


@pytest.mark.parametrize("manifest,expected", [
    pytest.param({"local_only": True}, None, id="local-only"),
    pytest.param({"heads_remote": "none"}, None, id="heads-remote-none"),
    pytest.param({}, "remote.origin.url", id="unset"),
    pytest.param({"heads_remote": "mirror"}, "remote.mirror.url", id="mirror"),
    pytest.param({"heads_remote": "/srv/repos/x.git"}, None, id="absolute"),
    pytest.param({"heads_remote": "../x.git"}, None, id="relative"),
    pytest.param({"heads_remote": "./x"}, None, id="dot"),
    pytest.param({"heads_remote": "~/x"}, None, id="home"),
    pytest.param({"heads_remote": "file:///srv/repos/x.git"}, None, id="file-url"),
    pytest.param({"heads_remote": "git@example.com:x.git"}, None, id="scp"),
    pytest.param({"heads_remote": "https://example.com/x.git"}, None, id="https"),
])
def test_checkpoint_url_key(manifest, expected):
    assert checkpoint_url_key(manifest) == expected
