from types import SimpleNamespace

import pytest


@pytest.mark.parametrize(("landing", "v55", "lab", "expected"), [
    (True, None, False, ["design"]),
    (False, object(), False, ["design"]),
    (False, None, False, ["design", "integration", "exchange"]),
    (False, None, True, ["design"]),
], ids=["landing", "v55", "factory", "lab"])
def test_init_tiers(load_session_module, landing, v55, lab, expected):
    host = SimpleNamespace(landing=lambda t: landing)
    t = SimpleNamespace(tiers=lambda: ["design"] if lab else ["design", "integration", "exchange"])
    module = load_session_module("init_tiers", host)
    assert module.init_tiers(t, v55) == expected
