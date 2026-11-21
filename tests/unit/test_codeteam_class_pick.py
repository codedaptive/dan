import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_class_pick import class_pick  # noqa: E402


SHARES = {"land": (2, 0), "full": (1, 1), "post": (1, 2), "pre": (1, 2), "dev": (1, 0)}


def running(cls, cost):
    return {"class": cls, "cost": cost, "state": "running"}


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
])
def test_class_pick(waiting, active, chosen):
    result = class_pick(waiting, active, SimpleNamespace(shares=SHARES, budget=8))
    assert result is (waiting[chosen] if chosen is not None else None)
