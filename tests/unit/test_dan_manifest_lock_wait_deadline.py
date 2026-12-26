# codechi:test zut
import pytest

from dan.manifest.lock_wait_deadline import lock_wait_deadline
from dan.manifest.reader import loads
from dan.model.errors import ManifestError


@pytest.mark.parametrize("source,expected", [
    pytest.param("[land]\n", 1800.0, id="absent"),
    pytest.param("[land]\nlock_wait_deadline_s = 90\n", 90.0, id="number"),
    pytest.param('[land]\nlock_wait_deadline_s = "30m"\n', None, id="non-number"),
])
def test_lock_wait_deadline(source, expected):
    team = loads(source)
    if expected is None:
        with pytest.raises(ManifestError):
            lock_wait_deadline(team)
    else:
        result = lock_wait_deadline(team)
        assert type(result) is float
        assert result == expected
