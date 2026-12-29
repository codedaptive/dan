# codechi:test zut
import pytest


@pytest.mark.parametrize("zone,slug,expected", [
    pytest.param("shared", "alpha", ("push-pending", None, None), id="push-pending"),
    pytest.param("shared", "beta", ("published", None, None), id="published"),
    pytest.param("loop", "alpha", ("failed", "zone-test", "test failed"), id="failed"),
    pytest.param("loop", "beta", None, id="missing-pair"),
])
def test_observe(publication_reader, zone, slug, expected):
    assert publication_reader.observe(zone, slug) == expected
