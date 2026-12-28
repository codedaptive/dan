# codechi:test zut
from dataclasses import MISSING, fields

import pytest

from dan.fakes.herdr_app import FakeHerdrApp
from dan.model.herdr_app_error import HerdrAppError
from dan.model.herdr_app_unknown import HerdrAppUnknown
from dan.ports.herdr_app import HerdrApp
from dan.ports.scheduler import SchedulerPorts


def test_scheduler_ports_requires_herdr_app():
    declared = {field.name: field for field in fields(SchedulerPorts)}
    assert "herdr_app" in declared
    assert declared["herdr_app"].type is HerdrApp
    assert declared["herdr_app"].default is MISSING
    assert declared["herdr_app"].default_factory is MISSING


@pytest.mark.parametrize("kwargs,known,steps,expected,error", [
    pytest.param({}, ([], []), [], [], None, id="fresh"),
    pytest.param(
        {}, (["s1"], ["t1"]),
        [("available",), ("name_space", "s1", "Space"),
         ("name_tab", "s1", "t1", "Tab"), ("available",)],
        [("available",), ("name_space", "s1", "Space"),
         ("name_tab", "s1", "t1", "Tab"), ("available",)],
        None, id="mixed-order",
    ),
    pytest.param(
        {}, (["s1"], []), [("name_space", "s1", "Space"), ("name_space", "s1", "Space")],
        [("name_space", "s1", "Space"), ("name_space", "s1", "Space")],
        None, id="repeated-space",
    ),
    pytest.param(
        {"available": False}, ([], ["t1"]), [("name_tab", "s1", "t1", "Tab")],
        [("name_tab", "s1", "t1", "Tab")], HerdrAppError, id="not-installed",
    ),
    pytest.param(
        {"error": "refused"}, (["s1"], []), [("name_space", "s1", "Space")],
        [("name_space", "s1", "Space")], HerdrAppError, id="error",
    ),
    pytest.param(
        {}, ([], []), [("name_space", "unknown", "Space")],
        [("name_space", "unknown", "Space")], HerdrAppUnknown, id="unknown-space",
    ),
])
def test_fake_herdr_app_calls(kwargs, known, steps, expected, error):
    app = FakeHerdrApp(**kwargs)
    for space_id in known[0]:
        app.know_space(space_id)
    for tab_id in known[1]:
        app.know_tab(tab_id)
    for method, *args in steps:
        if error:
            with pytest.raises(error) as caught:
                getattr(app, method)(*args)
            if error is HerdrAppError:
                assert not isinstance(caught.value, HerdrAppUnknown)
        else:
            getattr(app, method)(*args)
    assert app.calls == expected
