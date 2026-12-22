# codechi:test zut
import pytest

from dan.manifest.timed_wake import timed_wake_min
from dan.model.errors import ManifestError


@pytest.mark.parametrize(
    ("assistant", "expected"),
    [
        ({"name": "director"}, None),
        ({"name": "director", "timed_wake_min": 30}, 30),
        ({"name": "director", "timed_wake_min": 1}, 1),
    ],
)
def test_timed_wake_min(assistant, expected):
    assert timed_wake_min(assistant) == expected


@pytest.mark.parametrize(
    ("assistant", "names"),
    [
        ({"name": "director", "timed_wake_min": 0}, "director"),
        ({"name": "scout", "timed_wake_min": -5}, "scout"),
        ({"name": "director", "timed_wake_min": 30.0}, "director"),
        ({"name": "scout", "timed_wake_min": "30"}, "scout"),
        ({"name": "director", "timed_wake_min": True}, "director"),
        ({"timed_wake_min": 0}, "entry with no name"),
    ],
)
def test_timed_wake_min_refused(assistant, names):
    with pytest.raises(ManifestError) as excinfo:
        timed_wake_min(assistant)
    assert names in str(excinfo.value)
    assert repr(assistant["timed_wake_min"]) in str(excinfo.value)
