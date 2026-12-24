# codechi:test zut
import pytest
from dan.buildq.runner.ccjin_admits import ccjin_admits


@pytest.mark.parametrize("cls,running,waiting,slots,share,expected", [
    pytest.param("land", ["land"] * 6, ["dev"], 8, 2, False, id="land-reserves-dev-share"),
    pytest.param("dev", ["land"] * 6, ["dev"], 8, 2, True, id="dev-takes-reserved-share"),
    pytest.param("land", ["land"] * 8, ["dev"], 8, 2, False, id="full-refuses-land"),
    pytest.param("dev", ["land"] * 8, ["dev"], 8, 2, False, id="full-refuses-dev"),
    pytest.param("land", ["land"] * 6, ["land"], 8, 2, True, id="idle-dev-lends-share"),
    pytest.param("dev", ["dev"] * 2, ["land"], 8, 2, False, id="dev-reserves-land-share"),
    pytest.param("land", ["dev"] * 2, ["land"], 8, 2, True, id="land-takes-reserved-share"),
    pytest.param("land", ["land"] * 7, [], 8, 2, True, id="idle-dev-lends-last-slot"),
    pytest.param("land", [], ["dev"], 2, 2, True, id="clamped-share-keeps-a-land-slot"),
    pytest.param("dev", ["land"], ["dev"], 2, 2, True, id="clamped-share-admits-dev"),
    pytest.param("dev", [], ["land"], 1, 2, True, id="one-slot-admits-dev"),
    pytest.param("land", [], ["dev"], 1, 2, True, id="one-slot-admits-land"),
    pytest.param("post", ["full"] * 6, ["dev"], 8, 2, False, id="other-classes-share-land-side"),
    pytest.param("land", ["land"] * 7, ["dev"], 8, -1, True, id="negative-share-clamped-to-zero"),
])
def test_ccjin_admits(cls, running, waiting, slots, share, expected):
    assert ccjin_admits(cls, running, waiting, slots, share) is expected
