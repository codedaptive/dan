# codechi:test zut
import pytest

from dan.review.findings import validation_log


@pytest.mark.parametrize("config, expected", [
    ({"local": True}, "~/land-check-logs/abc.log"),
    ({"host": "val"}, "val:~/land-check-logs/abc.log"),
], ids=["local", "remote"])
def test_validation_log(config, expected):
    assert validation_log(config, "abc") == expected
