# codechi:test zut
from collections import Counter
from types import SimpleNamespace

import pytest

from dan.buildq.admission import class_pick, pool_totals


SHARES = {"land": (2, 0), "full": (1, 1), "post": (1, 2), "pre": (1, 2), "dev": (1, 0)}


def running(cls, cost, state="running", **extra):
    return {"class": cls, "cost": cost, "state": state, **extra}


@pytest.mark.parametrize("waiting,active,chosen", [
    pytest.param({"land": None, "dev": None}, [], None, id="nothing-waiting"),
    pytest.param({"post": {"cost": 1, "id": "post"}, "dev": {"cost": 1, "id": "dev"}},
                 [], "post", id="start-order"),
    pytest.param({"full": {"cost": 4, "id": "full"}, "dev": {"cost": 1, "id": "dev"}},
                 [running("full", 4)], "dev", id="past-share"),
    pytest.param({"dev": {"cost": 2, "id": "dev"}},
                 [running("dev", 3), running("land", 4)], None, id="budget-used"),
    pytest.param({"dev": {"cost": 2, "id": "dev"}},
                 [running("dev", 3), running("land", 3)], "dev", id="budget-fits"),
    pytest.param({"dev": {"cost": 2, "id": "dev"}},
                 [running("dev", None), running("land", 6)], "dev", id="unpriced"),
    pytest.param({"post": {"cost": 3, "id": "post"}, "dev": {"cost": 4, "id": "dev"}},
                 [running("post", 2)], "dev", id="reservation"),
    pytest.param({"dev": {"cost": 2, "id": "dev"}},
                 [running("dev", 3), running("land", 4, guarantee="quick")], "dev", id="quick-lane-free"),
    pytest.param({"dev": {"cost": 2, "id": "dev"}},
                 [running("dev", 3), running("land", 4, "queued")], "dev", id="queued-free"),
])
def test_class_pick(waiting, active, chosen):
    result = class_pick(waiting, active, SimpleNamespace(shares=SHARES, budget=8))
    assert result is (waiting[chosen] if chosen is not None else None)


@pytest.mark.parametrize("jobs, count, used", [
    pytest.param([], {}, 0, id="empty"),
    pytest.param([running("dev", 3), running("land", 4), running("dev", 9, "queued"), running("full", 5, "done")],
                 {"dev": 1, "land": 1}, 7, id="running-only"),
    pytest.param([running("dev", 2, guarantee="quick"), running("full", 5, guarantee="long"),
                  running("post", 1, guarantee="team")], {"post": 1}, 1, id="quick-long-out"),
    pytest.param([running("dev", None), running("land", 6)], {"dev": 1, "land": 1}, 6, id="unpriced"),
])
def test_pool_totals(jobs, count, used):
    assert pool_totals(jobs) == (Counter(count), used)
