# codechi:test zut
import pytest

from dan.manifest.lock_wait_deadline import lock_wait_deadline
from dan.manifest.reader import loads
from dan.model.errors import ManifestError


@pytest.mark.parametrize("source,expected", [
    pytest.param("[land]\n", 1800.0, id="absent"),
    pytest.param("[land]\nlock_wait_deadline_s = 90\n", 90.0, id="number"),
    pytest.param("[land]\nlock_wait_deadline_s = 1800.0\n", 1800.0, id="normal"),
    pytest.param("[land]\nlock_wait_deadline_s = 9223372036.0\n", 9223372036.0, id="below-bound"),
    pytest.param("[land]\nlock_wait_deadline_s = -5\n", -5.0, id="negative"),
    pytest.param("[land]\nlock_wait_deadline_s = -inf\n", float("-inf"), id="negative-infinity"),
    pytest.param("[land]\nlock_wait_deadline_s = nan\n", None, id="nan"),
    pytest.param("[land]\nlock_wait_deadline_s = inf\n", None, id="positive-infinity"),
    pytest.param("[land]\nlock_wait_deadline_s = 9223372036.854776\n", None, id="bound"),
    pytest.param("[land]\nlock_wait_deadline_s = 9223372037.0\n", None, id="above-bound"),
    pytest.param("[land]\nlock_wait_deadline_s = 1" + "0" * 400 + "\n", None, id="huge-integer"),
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
