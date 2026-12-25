# codechi:test rit
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize(("landing", "init_plan", "lab", "expected"), [
    (True, None, False, ["design"]),
    (False, object(), False, ["design"]),
    (False, None, False, ["design", "integration", "exchange"]),
    (False, None, True, ["design"]),
], ids=["landing", "plan", "factory", "lab"])
def test_init_tiers(landing, init_plan, lab, expected):
    from dan.runtime.init import plan as module
    t = SimpleNamespace(m={"land": {"enabled": landing}}, tiers=lambda: ["design"] if lab else ["design", "integration", "exchange"])
    assert module.init_tiers(t, plan=init_plan) == expected
