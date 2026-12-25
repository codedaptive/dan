# codechi:test zut
import pytest

from dan.testing.hooks import INHERITED_PREFIXES


@pytest.mark.parametrize("key,stripped", [
    ("CCDAN_MANIFEST", True),
    ("CCDAN_SESSION", True),
    ("CODETEAM_SESSION", True),
    ("HOME", False),
    ("PATH", False),
    ("XCCDAN_A", False),
])
def test_inherited_prefixes(key, stripped):
    assert key.startswith(INHERITED_PREFIXES) is stripped
