# codechi:test zut
import pytest

from dan.landing.release.allowed_next import allowed_next
from dan.landing.release.version import Version


@pytest.mark.parametrize("text,expected", [
    ("1.2.3", Version(1, 2, 3)), ("v0.1.0", Version(0, 1, 0)),
    ("1.2", None), ("v1.2.3-rc1", None), ("1.2.3.4", None), ("", None),
    ("-1.2.3", None), ("+1.2.3", None),
])
def test_version_parse(text, expected):
    assert Version.parse(text) == expected


@pytest.mark.parametrize("version,expected", [
    (Version(1, 2, 3), "1.2.3"), (Version(0, 1, 0), "0.1.0"),
])
def test_version_str(version, expected):
    assert str(version) == expected


@pytest.mark.parametrize("last,unpublished,expected", [
    (None, None, (Version(0, 1, 0), Version(1, 0, 0))),
    (Version(1, 1, 0), None, (Version(1, 1, 1), Version(1, 2, 0))),
    (Version(0, 3, 2), None, (Version(0, 3, 3), Version(0, 4, 0), Version(1, 0, 0))),
    (Version(1, 1, 0), Version(1, 2, 0), (Version(1, 2, 1), Version(1, 3, 0))),
    (Version(1, 2, 0), Version(1, 1, 0), (Version(1, 2, 1), Version(1, 3, 0))),
])
def test_allowed_next(last, unpublished, expected):
    assert allowed_next(last, unpublished) == expected
