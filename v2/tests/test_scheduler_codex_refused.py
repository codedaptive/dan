# codechi:test zit
from dataclasses import replace
from functools import partial
from pathlib import Path
from unittest.mock import Mock

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.manifest.codex_policy import CodexPolicy
from dan.model.codex_launch_refused import CodexLaunchRefused
from dan.paths.fault_log import fault_log_path
from dan.scheduler.codex_plugin_root import codex_plugin_root
from dan.scheduler.seat_turn import seat_turn
from dan.runtime.codex_launch_argv import codex_launch_argv
from dan.runtime.codex_profile_write import codex_profile_write
from dan.team.team import Team
from dan.testing.scheduler_codex import codex_version_stand_in, install_record_stand_in
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing.team import SAVE_PUSH_OFF
from loop_support import make_runtime


@pytest.fixture
def codex_start(tmp_path, team_inputs, request):
    case, binary_output = request.param
    record = install_record_stand_in("/synthetic/codex")
    if not record.get("codex_hooks_sha256"):
        record["codex_hooks_sha256"] = "44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a"
    if case == "unreadable-install":
        record = ValueError("synthetic-install-error")
    team = Team(*team_inputs(tmp_path, lanes=["a"], record=record,
                             manifest={"lanes": [{"name": "a", "path": ".", "harness": "codex"}]}), SAVE_PUSH_OFF)
    files = team.ports.files
    team.codex_profile_write = partial(codex_profile_write, files)
    policy = (CodexPolicy("proxy", {"base_url": "http://proxy.invalid/v1"})
              if case in ("policy-present", "late-refusal") else None)
    team.read_codex_policy = Mock(side_effect=CodexLaunchRefused("policy-shape", "synthetic malformed policy")
                                 if case in ("policy-shape", "early-refusal") else None, return_value=policy)
    team.codex_launch_argv = codex_launch_argv
    session = team.session("a")
    files.ensure_folder(session.cwd / ".claude")
    files.ensure_folder(team.home / "roles")
    files.write_text(team.home / "roles" / "a.md", "synthetic role")
    home = tmp_path / "home"
    codex_home = home / ".codex"
    files.ensure_folder(codex_home / "plugins/cache/dan-team/ccdan/1.0.0/hooks")
    files.write_text(codex_home / "config.toml", 'model_provider = "proxy"\n'
                     '[model_providers.proxy]\nbase_url = "http://proxy.invalid/v1"\n')
    files.write_text(codex_home / "plugins/cache/dan-team/ccdan/1.0.0/hooks/hooks.json", "{}")
    panes, logs = FakeHerdr({}), []
    rt = make_runtime(team, log=logs.append, herdr=panes)
    codex_version_stand_in(rt.ports.proc, "/synthetic/codex", binary_output)
    rt.ports = replace(rt.ports, files=files, clock=team.ports.clock,
                       child_env=partial(dict, HOME=str(home), CODEX_HOME=str(codex_home)))
    rt.files, rt.clock = files, team.ports.clock
    return team, session, rt, panes, logs, home, codex_home


@pytest.mark.parametrize("codex_start,reason", [
    (("policy-missing", b"codex-cli 0.179.0\n"), "policy-missing"),
    (("policy-shape", b"codex-cli 0.179.0\n"), "policy-shape"),
    (("unreadable-install", b"codex-cli 0.179.0\n"), "synthetic-install-error"),
    (("early-refusal", b"codex-cli 0.180.0\n"), "policy-shape"),
    (("late-refusal", b"codex-cli 0.180.0\n"), "codex-trust-stale"),
], indirect=["codex_start"])
def test_start_codex_refusal(codex_start, reason):
    team, session, rt, panes, logs, home, codex_home = codex_start
    files = team.ports.files
    if reason == "codex-trust-stale":
        tab_create = panes.tab_create

        def change_hooks(*args):
            result = tab_create(*args)
            files.write_text(codex_home / "plugins/cache/dan-team/ccdan/1.0.0/hooks/hooks.json", '{"changed":true}')
            return result

        panes.tab_create = change_hooks
    started = rt.start(session, {})
    if reason != "synthetic-install-error":
        team.read_codex_policy.assert_called_once_with()
    assert started is False
    if reason != "codex-trust-stale":
        assert panes.pane_calls == []
    assert panes.runs == []
    assert not files.exists(team.dir / "launch" / "a.sh")
    faults = files.read_text(fault_log_path(str(home))).splitlines()
    assert len(faults) == 1
    fault = parse_fault_line(faults[0])
    assert fault is not None
    assert reason in fault.reason
    assert any(reason in line for line in logs)


@pytest.mark.parametrize("function,record", [
    pytest.param(seat_turn, {"sid": "01a2a4b0-a168-7641-93fe-78e8b4a3e35d"}, id="seat-turn"),
    pytest.param(codex_plugin_root, {}, id="plugin-root"),
])
@pytest.mark.parametrize("clear", [False, True], ids=["once", "clear-then-refuse"])
def test_codex_home_refusal_fault(scenario, rollout_stand_in, function, record, clear):
    team, _, _, rt = scenario
    team.data.manifest["lanes"] = [{"name": "a", "harness": "codex"}]
    session, rec = team.session("a"), record.copy()
    home = Path(rt.ports.child_env()["HOME"]) / ".codex"
    rollout_stand_in(home, "rollout-2026-12-23T14-56-08-01a2a4b0-a168-7641-93fe-78e8b4a3e35d.jsonl")
    rt.files.ensure_folder(home / "plugins/cache" / f"dan-{Path(team.manifest).stem}" / "ccdan/1.0.0")
    launch = team.dir / "launch" / "a.sh"
    rt.files.ensure_folder(launch.parent)
    rt.files.write_text(launch, "")
    assert function(rt, session, rec) is None
    assert function(rt, session, rec) is None
    log = fault_log_path(rt.ports.child_env()["HOME"])
    assert rt.files.exists(log)
    lines = rt.files.read_text(log).splitlines()
    assert len(lines) == 1
    fault = parse_fault_line(lines[0])
    assert fault is not None
    assert (fault.reason, fault.tool, fault.folder) == ("codex-home-refused", "codeteam2", str(session.cwd))
    if clear:
        rt.files.write_text(launch, f"export CODEX_HOME={home}\n")
        assert function(rt, session, rec) is not None
        rt.files.write_text(launch, "")
        assert function(rt, session, rec) is None
        lines = rt.files.read_text(log).splitlines()
        assert len(lines) == 2
        fault = parse_fault_line(lines[1])
        assert fault is not None
        assert (fault.reason, fault.tool, fault.folder) == ("codex-home-refused", "codeteam2", str(session.cwd))
