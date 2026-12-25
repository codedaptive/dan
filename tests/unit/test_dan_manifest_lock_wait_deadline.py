# codechi:test zut
import pytest

from dan.manifest.lock_wait_deadline import lock_wait_deadline
from dan.model.errors import ManifestError


@pytest.mark.parametrize("manifest,expected", [
    pytest.param({"land": {"lock_wait_deadline_s": 1800}}, 1800.0, id="set-int"),
    pytest.param({"land": {"lock_wait_deadline_s": 2.5}}, 2.5, id="set-float"),
    pytest.param({"land": {"lock_wait_deadline_s": 0}}, 0.0, id="zero"),
    pytest.param({"land": {}}, 1800.0, id="unset-key"),
    pytest.param({}, 1800.0, id="absent-land"),
    pytest.param({"land": {"lock_wait_deadline_s": "30"}}, ("lock_wait_deadline_s", "'30'"), id="string"),
    pytest.param({"land": {"lock_wait_deadline_s": True}}, ("lock_wait_deadline_s", "True"), id="bool"),
    pytest.param({"land": {"lock_wait_deadline_s": -5}}, ("lock_wait_deadline_s", "-5"), id="negative"),
    pytest.param({"land": {"lock_wait_deadline_s": float("nan")}}, ("lock_wait_deadline_s", "nan"), id="nan"),
    pytest.param({"land": "x"}, ("[land]", "str"), id="land-not-table"),
])
def test_lock_wait_deadline(manifest, expected):
    if isinstance(expected, tuple):
        with pytest.raises(ManifestError) as raised:
            lock_wait_deadline(manifest)
        assert all(part in str(raised.value) for part in expected)
        return
    result = lock_wait_deadline(manifest)
    assert type(result) is float
    assert result == expected
