# codechi:test zut
import pytest

from dan.manifest.mirror_on import mirror_on


@pytest.mark.parametrize("manifest,save_push,on", [
    pytest.param(None, False, True, id="none-manifest"),
    pytest.param({}, False, True, id="unset"),
    pytest.param({"mirror_remote": ""}, False, True, id="blank"),
    pytest.param({"mirror_remote": "   "}, False, True, id="whitespace-only"),
    pytest.param({"mirror_remote": "https://example.com/x.git"}, False, True, id="url"),
    pytest.param({"mirror_remote": "backup"}, False, True, id="name"),
    pytest.param({"mirror_remote": "none"}, False, False, id="none-remote"),
    pytest.param({"mirror_remote": " none "}, False, True, id="none-remote-padded"),
    pytest.param({"local_only": True, "mirror_remote": "https://example.com/x.git"}, False, False, id="local-only"),
    pytest.param({"local_only": False}, False, True, id="local-only-false"),
    pytest.param({"mirror_remote": "https://example.com/x.git"}, True, False, id="effective-save-push"),
    pytest.param(None, True, False, id="none-manifest-effective-save-push"),
    pytest.param({"mirror_remote": "backup"}, ..., True, id="save-push-omitted"),
])
def test_mirror_on(manifest, save_push, on):
    actual = mirror_on(manifest) if save_push is ... else mirror_on(manifest, save_push)
    assert actual is on
