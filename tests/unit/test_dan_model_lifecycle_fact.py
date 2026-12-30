from dataclasses import FrozenInstanceError

import pytest


@pytest.mark.parametrize("kind,values,absent", [
    pytest.param("join", {"revision": "rev-1", "set": "batch-1"}, ("outcome", "pushed", "remote"), id="join"),
    pytest.param("join", {"revision": "rev-1", "set": None}, ("outcome", "pushed", "remote"), id="join-no-set"),
    pytest.param("zone-test-pass", {"revision": "rev-1", "outcome": "passed"}, ("set", "pushed", "remote"),
                 id="zone-test-pass"),
    pytest.param("push-verified", {"pushed": "rev-1", "remote": "origin"}, ("revision", "set", "outcome"),
                 id="push-verified"),
])
def test_lifecycle_fact(kind, values, absent):
    from dan.model.lifecycle_fact import LifecycleFact

    fact = LifecycleFact(kind=kind, **values)
    assert fact.kind == kind
    for name, value in values.items():
        assert getattr(fact, name) == value
    for name in absent:
        assert not hasattr(fact, name)
    with pytest.raises((FrozenInstanceError, AttributeError)):
        fact.kind = "changed"
