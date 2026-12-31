import json
import os
from dataclasses import fields
from itertools import count
from pathlib import Path
from unittest.mock import patch

import pytest

from dan.model.errors import JinError
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.program.zone import LocalZone, ROOT
from dan.testing.zone import Checkout
from dan.zone.ccjin_exit import NO_VERDICT
from dan.zone.cmd_covered import cmd_covered
from dan.zone.ports import ZoneContext
from dan.zone.cmd_test_run import cmd_test


def test_cmd_covered_jin_disabled(zone_ports, tmp_path, capsys):
    Checkout(zone_ports, {"pkg/x": "ok"})
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_text(manifest, "[land]\njin = 0\n")
    zone_ports.env[env_name("CODETEAM_MANIFEST")] = str(manifest)
    local = LocalZone(**{field.name: getattr(zone_ports, field.name) for field in fields(ZoneContext)})
    local.proc = zone_ports.proc
    local.git = zone_ports.git
    original_env = dict(local.env)

    assert cmd_covered([], ports=local) == 1
    assert "not covered" in capsys.readouterr().out
    assert not local.proc.processes
    assert local.env == original_env


def test_cmd_test_missing_jin(zone_ports, tmp_path, capsys):
    Checkout(zone_ports, {"pkg/x": "ok"})
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_text(manifest, "[land]\njin = 2\n")
    zone_ports.env.update({env_name("CODETEAM_MANIFEST"): str(manifest), env_name("CODETEAM_CCTING"): "ccting"})
    local = LocalZone(**{field.name: getattr(zone_ports, field.name) for field in fields(ZoneContext)})
    local.proc = zone_ports.proc
    local.git = zone_ports.git
    calls = []
    wrapper = str(ROOT / "bin/ccjin")

    def missing_jin(call):
        calls.append(call)
        return 0, Result(127, stderr=b"ccjin: not found\n")

    local.proc.programs["ccting"] = lambda call: (0, Result(0))
    local.proc.programs[wrapper] = missing_jin
    original_env = dict(local.env)
    assert cmd_test(["--", "ignored"], ports=local) == NO_VERDICT
    output = capsys.readouterr().out
    assert "cannot run" in output
    assert "PASS" not in output
    assert len(calls) == 1
    assert calls[0].argv == (wrapper, "prove", "--level", "zut", "--json")
    assert calls[0].cwd == str(local.cwd)
    assert local.env == original_env


@pytest.mark.parametrize("unavailable", [False, True], ids=["retry-and-new-command", "ting-unavailable"])
def test_cmd_test_slot_sync(zone_ports, tmp_path, capsys, unavailable):
    from dan.adapters.ting_sync import TingSync

    Checkout(zone_ports, {"pkg/x": "ok"})
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_text(manifest, "[land]\njin = 2\n")
    zone_ports.env.update({env_name("CODETEAM_MANIFEST"): str(manifest),
                           env_name("CODETEAM_BUILDQ_TICKET"): "T", env_name("CODETEAM_CCTING"): "ccting"})
    zone_ports.files.ensure_folder(zone_ports.queue)
    job = {"ticket": "T", "kind": "run", "class": "dev", "state": "running", "submitted": 1,
           "key": "k", "command": [], "worktree": str(zone_ports.cwd), "test_flags": [],
           "record": None, "fallback": True}
    zone_ports.files.write_text(zone_ports.queue / "T.json", json.dumps(job))
    zone_ports.proc.files = zone_ports.files
    tokens, fallback_tokens, events, draws = count(1), count(1), [], []
    def nonce(size):
        value = f"{next(tokens):0{size * 2}x}"
        draws.append(value)
        return value
    zone_ports.nonce = nonce
    original_env = dict(zone_ports.env)
    proof = {"exit": 0, "inventory": 1, "answered": 0, "ran": 1, "remaining": 0,
             "tests": [{"test": "unit/example", "outcome": "pass", "result_id": "result-pass",
                        "seconds": 0.1, "answered": False, "disputed": False}],
             "refusal": None, "findings": [], "feedback": []}
    ting_unavailable = [unavailable]
    def ting(call):
        events.append(("ting", call))
        return 0, Result(1 if ting_unavailable[0] else 0)

    emitter_pid = os.getpid()
    def wrapper(call):
        assert all(call.env.get(key) == value for key, value in original_env.items())
        try:
            with patch("os.getppid", return_value=emitter_pid):
                ready = TingSync.for_slot(zone_ports.proc, call.env,
                                          operation_id=f"fallback-{next(fallback_tokens)}").before_slot(
                                              Path(call.cwd), call.env)
        except JinError:
            ready = False
        if ready is False:
            return 0, Result(4, stderr=b"Ting unavailable\n")
        events.append(("jin", call))
        attempts = sum(event == "jin" for event, _ in events)
        if not unavailable and attempts == 1:
            return 0, Result(5)
        return 0, Result(0, json.dumps(proof).encode())

    zone_ports.proc.programs["ccting"] = ting
    zone_ports.proc.programs[str(ROOT / "bin/ccjin")] = wrapper
    def command(local):
        result = cmd_test(["--", "ignored"], ports=local)
        assert local.env == original_env
        return result

    local = LocalZone(**{field.name: getattr(zone_ports, field.name) for field in fields(ZoneContext)})
    local.proc, local.git = zone_ports.proc, zone_ports.git
    if unavailable:
        for offline in (True, False):
            ting_unavailable[0] = offline
            assert command(local) == NO_VERDICT
            assert [event for event, _ in events] == ["ting"]
            assert "result-pass" not in capsys.readouterr().out
        local = LocalZone(**{field.name: getattr(zone_ports, field.name) for field in fields(ZoneContext)})
        local.proc, local.git = zone_ports.proc, zone_ports.git
        assert command(local) == 0
        assert [event for event, _ in events] == ["ting", "ting", "jin"]
        assert "result-pass" in capsys.readouterr().out
    else:
        assert command(local) == 0
        first_draws = tuple(draws)
        assert first_draws
        local = LocalZone(**{field.name: getattr(zone_ports, field.name) for field in fields(ZoneContext)})
        local.proc, local.git = zone_ports.proc, zone_ports.git
        assert command(local) == 0
        second_draws = draws[len(first_draws):]
        assert second_draws
        assert set(first_draws).isdisjoint(second_draws)
        assert [event for event, _ in events] == ["ting", "jin", "jin", "ting", "jin"]
        assert capsys.readouterr().out.count("result-pass") == 2
    for event, call in events:
        if event == "jin":
            assert call.cwd == str(zone_ports.cwd)
        else:
            assert call.cwd == str(zone_ports.cwd) or str(zone_ports.cwd) in " ".join(call.argv)
    assert zone_ports.env == original_env
