# codechi:test zit
import pytest

from dan.model.errors import JjError
from dan.model.wuji import supported_version


@pytest.mark.parametrize("version,expected,error", [
    pytest.param("1.3.1+build", (1, 3, 1), None, id="minimum"),
    pytest.param("1.4.0", (1, 4, 0), None, id="later"),
    pytest.param("1.3.0", None, r"^ccwuji 1\.3\.0 found; need 1\.3\.1 or later$", id="below-minimum"),
    pytest.param("0.9.5", None, r"need 1\.3\.1 or later", id="old-minimum"),
    pytest.param("unreadable", None, r"need 1\.3\.1 or later", id="unreadable"),
    pytest.param(None, None, r"need 1\.3\.1 or later", id="missing"),
])
def test_version_floor(version, expected, error):
    if error is None:
        assert supported_version({"version": version}) == expected
    else:
        with pytest.raises(JjError, match=error) as caught:
            supported_version({"version": version})
        assert caught.value.answer is None
