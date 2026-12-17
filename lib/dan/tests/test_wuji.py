# codechi:test zit
import pytest

from dan.model.errors import JjError
from dan.model.wuji import supported_version


def test_version_floor():
    assert supported_version({"version": "0.9.4+build"}) == (0, 9, 4)
    for version in ("0.9.3", "unreadable", None):
        with pytest.raises(JjError, match="need 0.9.4 or later") as caught:
            supported_version({"version": version})
        assert caught.value.answer is None
