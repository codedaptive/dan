# codechi:test zit
import sys
from dataclasses import replace
from functools import partial
from types import SimpleNamespace

import pytest

from dan.failures.append_fault import append_fault
from dan.paths.fault_log import fault_log_path
from dan.testing import scheduler as loop
from loop_support import FakeTeam, make_runtime


@pytest.mark.parametrize("first_sighting, extra_tick, expected", [
    pytest.param(False, False, 1, id="repeated"),
    pytest.param(False, True, 1, id="no-new-line"),
    pytest.param(True, False, 0, id="first-sighting-after-restart"),
])
def test_backup_repeated_mirror_fault(tmp_path, first_sighting, extra_tick, expected):
    team = FakeTeam(tmp_path, [])
    team.t.m["seats"] = {"orchestrator": "Test Orchestrator"}
    team.mirror = SimpleNamespace(repo=tmp_path, m={})
    team.mirror_min = 60
    team.manifest = "/teams/fake.toml"
    team.backup_remote = lambda: ("mirror", "")
    store = loop.FakeMailStore(loop.clock)
    rt = make_runtime(team, log=[].append, herdr=object(), store=store, transport=object())
    rt.ports = replace(rt.ports, child_env=partial(dict, HOME=str(tmp_path / "home")))
    rt.backup_branches = lambda: ["lane/a"]
    loop.capture_job(rt.ports.proc, sys.executable, [])
    path = fault_log_path(rt.ports.child_env()["HOME"])
    st = {}

    if not first_sighting:
        rt.backup(st, rt.clock.now())
        assert store.recent(limit=-1) == []
    for folder in ("/work/first", "/work/second"):
        rt.clock.sleep(10)
        append_fault(rt.files, rt.clock, path, tool="scheduler", version="1", reason="mirror-overrun",
                     folder=folder, minutes_lost=0.0)
    rt.clock.sleep(10)
    rt.backup(st, rt.clock.now())
    notes = [row for row in store.recent(limit=-1) if row["kind"] == "NOTE"]
    assert len(notes) == expected
    if expected:
        assert (notes[0]["channel"], notes[0]["sender"], notes[0]["recipient"], notes[0]["target"]) == (
            "general", "ccdan", "Test Orchestrator", "orc"
        )
        assert notes[0]["body"] == (
            "fault mirror-overrun seen twice within 60 minutes, in /work/first and /work/second"
        )
    if extra_tick:
        rt.clock.sleep(10)
        rt.backup(st, rt.clock.now())
        assert len([row for row in store.recent(limit=-1) if row["kind"] == "NOTE"]) == 1
