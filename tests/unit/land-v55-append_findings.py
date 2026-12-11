"""Contracts for appending findings under the team's lock."""
import copy
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def appender():
    events = []
    locked = [False]
    team = object()
    loaded = [{"id": "W1#1"}, {"id": "W1#2"}]

    class Lock:
        def __init__(self, actual_team):
            assert actual_team is team
            assert not locked[0]
            events.append("lock")

        def __enter__(self):
            assert not locked[0]
            locked[0] = True
            events.append("enter")

        def __exit__(self, *args):
            assert locked[0]
            locked[0] = False
            events.append("exit")

    def load(actual_team, f):
        assert actual_team is team and f == "W1" and locked[0]
        events.append("load")
        return loaded

    def save(actual_team, f, items):
        assert actual_team is team and f == "W1" and locked[0]
        events.append(("save", copy.deepcopy(items)))

    host = SimpleNamespace(FindingsLock=Lock, load_findings=load, save_findings=save)
    spec = importlib.util.spec_from_file_location("append_findings_unit", ROOT / "bin/land_v55/append_findings.py")
    module = importlib.util.module_from_spec(spec)
    module.host = host
    spec.loader.exec_module(module)
    return SimpleNamespace(append=module.append_findings, team=team, events=events,
                           locked=locked, loaded=loaded, host=host)


@pytest.mark.parametrize("made, mutate", [
    pytest.param([{"id": "W1#3"}, {"id": "W1#4"}], False, id="appends-rows-in-order"),
    pytest.param([{"id": "W1#3"}], True, id="build-mutation-does-not-leak"),
    pytest.param([], False, id="empty-rows-not-saved"),
    pytest.param(ValueError("build failed"), False, id="build-error-propagates"),
])
def test_build_runs_under_lock_and_only_its_rows_are_saved(appender, made, mutate):
    def build(items):
        assert appender.locked[0]
        appender.events.append(("build", copy.deepcopy(items)))
        if mutate:
            items.append({"id": "transient"})
        if isinstance(made, Exception):
            raise made
        return made

    if isinstance(made, Exception):
        with pytest.raises(ValueError) as caught:
            appender.append(appender.team, "W1", build)
        assert caught.value is made
    else:
        assert appender.append(appender.team, "W1", build) == made
    save = [("save", [{"id": "W1#1"}, {"id": "W1#2"}, *made])] if made and not isinstance(made, Exception) else []
    assert appender.events == ["lock", "enter", "load", ("build", [{"id": "W1#1"}, {"id": "W1#2"}]), *save, "exit"]
    assert appender.loaded == [{"id": "W1#1"}, {"id": "W1#2"}]
    assert not appender.locked[0]


def test_load_error_propagates_without_building_or_saving(appender):
    failure = ValueError("load failed")

    def load(team, f):
        assert team is appender.team and f == "W1" and appender.locked[0]
        appender.events.append("load")
        raise failure

    def build(items):
        appender.events.append("build")
        return []

    appender.host.load_findings = load
    with pytest.raises(ValueError) as caught:
        appender.append(appender.team, "W1", build)
    assert caught.value is failure
    assert appender.events == ["lock", "enter", "load", "exit"]
    assert not appender.locked[0]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
