# codechi:test zit
import json
import sys
from dataclasses import replace
from functools import partial
from types import SimpleNamespace

import pytest

from dan.failures.append_fault import append_fault
from dan.paths.fault_log import fault_log_path
from dan.testing import scheduler as loop
from loop_support import FakeTeam, make_runtime


def _setup(team_zit_path):
    team = FakeTeam(team_zit_path, [])
    team.t.m["seats"] = {"orchestrator": "Test Orchestrator"}
    team.mirror = SimpleNamespace(repo=team_zit_path, m={})
    team.mirror_min = 60
    team.manifest = "/teams/fake.toml"
    team.backup_remote = lambda: ("mirror", "")
    clock = loop.clock
    store = loop.FakeMailStore(clock)

    def runtime():
        rt = make_runtime(team, log=[].append, herdr=object(), store=store, transport=object(), clock=clock)
        rt.ports = replace(rt.ports, child_env=partial(dict, HOME=str(team_zit_path / "home")))
        rt.backup_branches = lambda: ["lane/a"]
        loop.capture_job(rt.ports.proc, sys.executable, [])
        return rt

    return runtime, store, clock


@pytest.mark.parametrize("first_sighting, extra_tick, restart, fractional, expected", [
    pytest.param(False, False, False, False, 1, id="repeated"),
    pytest.param(False, True, False, False, 1, id="no-new-line"),
    pytest.param(True, False, False, False, 0, id="first-sighting-no-mark"),
    pytest.param(False, True, True, False, 1, id="json-round-trip-restart"),
    pytest.param(False, True, False, True, 1, id="fractional-same-second"),
])
def test_backup_repeated_mirror_fault(team_zit_path, first_sighting, extra_tick, restart, fractional, expected):
    runtime, store, clock = _setup(team_zit_path)
    rt = runtime()
    path = fault_log_path(rt.ports.child_env()["HOME"])
    st = {}
    folders = (str(team_zit_path / "first"), str(team_zit_path / "second"))
    if fractional:
        clock.sleep(0.5)
        append_fault(rt.files, clock, path, tool="scheduler", version="1", reason="mirror-overrun",
                     folder=folders[0], minutes_lost=0.0)
        clock.sleep(10)
        folders = folders[1:]

    if not first_sighting:
        rt.backup(st, clock.now())
        assert store.recent(limit=-1) == []
    if restart:
        st = json.loads(json.dumps(st))
    for folder in folders:
        if not fractional:
            clock.sleep(10)
        append_fault(rt.files, clock, path, tool="scheduler", version="1", reason="mirror-overrun",
                     folder=folder, minutes_lost=0.0)
    if restart:
        rt = runtime()
    rt.clock.sleep(10)
    rt.backup(st, rt.clock.now())
    notes = [row for row in store.recent(limit=-1) if row["kind"] == "NOTE"]
    assert len(notes) == expected
    if expected:
        assert (notes[0]["channel"], notes[0]["sender"], notes[0]["recipient"], notes[0]["target"]) == (
            "general", "ccdan", "Test Orchestrator", "orc"
        )
        assert notes[0]["body"] == (
            f"fault mirror-overrun seen twice within 60 minutes, in {team_zit_path / 'first'} and "
            f"{team_zit_path / 'second'}; owner Dan"
        )
    if extra_tick:
        rt.clock.sleep(10)
        rt.backup(st, rt.clock.now())
        assert len([row for row in store.recent(limit=-1) if row["kind"] == "NOTE"]) == 1


def test_backup_mirror_fault_same_second_after_alert(team_zit_path):
    runtime, store, clock = _setup(team_zit_path)
    rt = runtime()
    path = fault_log_path(rt.ports.child_env()["HOME"])
    st = {}
    clock.sleep(10)
    append_fault(rt.files, clock, path, tool="scheduler", version="1", reason="mirror-overrun",
                 folder=str(team_zit_path / "first"), minutes_lost=0.0)
    clock.sleep(10)
    rt.backup(st, clock.now())
    assert len([row for row in store.recent(limit=-1) if row["kind"] == "NOTE"]) == 0
    clock.sleep(0.2)
    append_fault(rt.files, clock, path, tool="scheduler", version="1", reason="mirror-overrun",
                 folder=str(team_zit_path / "second"), minutes_lost=0.0)
    clock.sleep(0.3)
    rt.backup(st, clock.now())
    assert len([row for row in store.recent(limit=-1) if row["kind"] == "NOTE"]) == 1
    clock.sleep(0.3)
    rt.backup(st, clock.now())
    assert len([row for row in store.recent(limit=-1) if row["kind"] == "NOTE"]) == 1
