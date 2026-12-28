# codechi:test zut
from dataclasses import MISSING, fields

import pytest

from dan.fakes.herdr_app import FakeHerdrApp
from dan.model.herdr_app_error import HerdrAppError
from dan.ports.herdr_app import HerdrApp
from dan.ports.scheduler import SchedulerPorts


def test_scheduler_ports_requires_herdr_app():
    declared = {field.name: field for field in fields(SchedulerPorts)}
    assert "herdr_app" in declared
    assert declared["herdr_app"].type is HerdrApp
    assert declared["herdr_app"].default is MISSING
    assert declared["herdr_app"].default_factory is MISSING


@pytest.mark.parametrize("kwargs,steps,expected", [
    pytest.param({}, [], [], id="fresh"),
    pytest.param(
        {},
        [("available",), ("name_space", "s1", "Space"),
         ("name_tab", "s1", "t1", "Tab"), ("available",)],
        [("available",), ("name_space", "s1", "Space"),
         ("name_tab", "s1", "t1", "Tab"), ("available",)],
        id="mixed-order",
    ),
    pytest.param(
        {}, [("name_space", "s1", "Space"), ("name_space", "s1", "Space")],
        [("name_space", "s1", "Space"), ("name_space", "s1", "Space")],
        id="repeated-space",
    ),
    pytest.param(
        {"available": False}, [("name_tab", "s1", "t1", "Tab")],
        [("name_tab", "s1", "t1", "Tab")], id="not-installed",
    ),
    pytest.param(
        {"error": "refused"}, [("name_space", "s1", "Space")],
        [("name_space", "s1", "Space")], id="error",
    ),
])
def test_fake_herdr_app_calls(kwargs, steps, expected):
    app = FakeHerdrApp(**kwargs)
    for method, *args in steps:
        if kwargs.get("available") is False or "error" in kwargs:
            with pytest.raises(HerdrAppError):
                getattr(app, method)(*args)
        else:
            getattr(app, method)(*args)
    assert app.calls == expected
