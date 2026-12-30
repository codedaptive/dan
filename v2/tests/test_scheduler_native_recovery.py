# codechi:test zit
from dataclasses import replace
from functools import partial
import shlex
from unittest.mock import Mock

import pytest

from dan.team.team import Team
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing.team import SAVE_PUSH_OFF
from loop_support import make_runtime


@pytest.mark.parametrize("present,selected", [
    pytest.param((), None, id="transcript-only"),
    pytest.param(("handoff.md",), "handoff.md", id="legacy-only"),
    pytest.param(("reports/handoff.md",), "reports/handoff.md", id="canonical-only"),
    pytest.param(("handoff.md", "reports/handoff.md"), "reports/handoff.md", id="canonical-wins"),
])
def test_write_launch_script_cold_recovery(tmp_path, team_inputs, present, selected):
    team = Team(*team_inputs(tmp_path, product="synthetic-team", lanes=["alpha"]), SAVE_PUSH_OFF)
    files = team.ports.files
    ledger = tmp_path / "workcrews/alpha/ledger"
    canonical = str(ledger / "reports/handoff.md")
    for name in present:
        path = ledger / name
        files.ensure_folder(path.parent)
        files.write_text(path, "synthetic old handoff")
    script, _ = team.write_launch_script(team.session("alpha"), mail="synthetic queued message")
    argv = shlex.split(files.read_text(script).split("\nexec ", 1)[1])
    prompt = argv[-1]
    lower = prompt.lower()
    assert "synthetic-team" in prompt and "Coord-alpha" in prompt
    assert "transcript" in lower and "journal" in lower and "fact" in lower
    assert "hold" in lower and "first message" in lower
    assert lower.index("journal") < lower.index("transcript") < lower.index("synthetic queued message")
    assert prompt.count("synthetic queued message") == 1
    assert "next handoff" in lower and canonical in prompt[lower.index("next handoff"):]
    assert prompt.count(canonical) == (2 if selected == "reports/handoff.md" else 1)
    if selected is None:
        assert "no earlier handoff" in lower
    else:
        assert str(ledger / selected) in prompt[lower.index("earlier handoff"):lower.index("journal")]
    if "handoff.md" in present and selected != "handoff.md":
        assert str(ledger / "handoff.md") not in prompt


@pytest.mark.parametrize("key,assistants,ledger", [
    pytest.param("alpha", {}, "workcrews/alpha/ledger", id="coordinator"),
    pytest.param("backporter", {"backporter": {"agent": "backporter"}}, "design/backporter/ledger", id="backporter"),
])
def test_write_launch_script_explicit_cold_prompt(tmp_path, team_inputs, key, assistants, ledger):
    team = Team(*team_inputs(tmp_path, product="synthetic-team", lanes=["alpha"], assistants=assistants),
                SAVE_PUSH_OFF)
    files = team.ports.files
    role = team.home / "roles" / f"{key}.md"
    files.ensure_folder(role.parent)
    files.write_text(role, "synthetic role")
    script, _ = team.write_launch_script(team.session(key), first_prompt="/seat-resume synthetic-key")
    argv = shlex.split(files.read_text(script).split("\nexec ", 1)[1])
    assert argv[-1] == "/seat-resume synthetic-key"
    appended = files.read_text(argv[argv.index("--append-system-prompt-file") + 1])
    assert "synthetic role" in appended and "synthetic-team" in appended
    assert team.session(key).display in appended
    assert "journal" in appended.lower() and "transcript" in appended.lower()
    assert str(tmp_path / ledger / "reports/handoff.md") in appended


@pytest.mark.parametrize("harness,model,mode", [
    pytest.param("agy", "gemini-helium-high", "fresh", id="agy-fresh"),
    pytest.param("agy", "gemini-helium-high", "clear", id="agy-clear"),
    pytest.param("agy", "gemini-helium-high", "resume", id="agy-resume"),
    pytest.param("grok", "grok-4.7", "fresh", id="grok-fresh"),
    pytest.param("grok", "grok-4.7", "clear", id="grok-clear"),
    pytest.param("grok", "grok-4.7", "resume", id="grok-resume"),
])
def test_native_start_recovery(tmp_path, team_inputs, harness, model, mode):
    team = Team(*team_inputs(tmp_path, product="synthetic-team", lanes=["a"], cfg={"lane_model": model},
                             manifest={"lanes": [{"name": "a", "path": ".", "harness": harness}]}),
                SAVE_PUSH_OFF)
    files, session = team.ports.files, team.session("a")
    files.ensure_folder(session.cwd / ".claude")
    files.ensure_folder(team.home / "roles")
    files.write_text(team.home / "roles" / "a.md", "synthetic role")
    binary = f"/synthetic/{harness}"
    old_sid = "12345678-1234-4234-8234-123456789abc"
    expected_argv = {
        ("agy", False): [binary, "--model", model],
        ("agy", True): [binary, "--model", model, "--conversation", old_sid],
        ("grok", False): [binary, "--model", model, "--cwd", str(session.cwd)],
        ("grok", True): [binary, "--model", model, "--cwd", str(session.cwd), "--resume", old_sid],
    }
    team.native_pilot_binary = lambda harness, record_path: binary
    team.native_launch_argv = Mock(return_value=expected_argv[harness, mode == "resume"])
    rt = make_runtime(team, log=lambda _: None, herdr=FakeHerdr({}))
    rt.ports = replace(rt.ports, files=files, clock=team.ports.clock,
                       child_env=partial(dict, HOME=str(tmp_path / "home"), PATH="/synthetic/bin"))
    rt.files, rt.clock = files, team.ports.clock
    state = {"a": {"sid": old_sid}} if mode == "resume" else {}
    if mode == "clear":
        state = {"a": {"seat_resume": "synthetic-key"}}
    mid = rt.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "synthetic queued message")
    assert rt.start(session, state, resume=mode == "resume")
    argv = shlex.split(files.read_text(team.dir / "launch" / "a.sh").split("\nexec ", 1)[1])
    prompt = argv[argv.index("-i") + 1] if harness == "agy" else argv[-1]
    assert argv[:3] == [binary, "--model", model]
    canonical = str(tmp_path / "workcrews/a/ledger/reports/handoff.md")
    if mode == "resume":
        flag = "--conversation" if harness == "agy" else "--resume"
        assert argv[argv.index(flag) + 1] == old_sid
        assert team.native_launch_argv.call_args.args[-1] == old_sid
        assert canonical not in prompt
    else:
        lower = prompt.lower()
        assert "synthetic-team" in prompt and "Coord-a" in prompt
        assert "journal" in lower and "transcript" in lower and canonical in prompt
        assert "hold" in lower and "first message" in lower
        assert lower.index("journal") < lower.index("transcript")
    if mode == "clear":
        assert "/seat-resume synthetic-key" in prompt
        assert rt.store.get(mid)["state"] == "queued"
        assert state["a"]["startup_mids"] == []
    else:
        assert prompt.count("synthetic queued message") == 1
        assert rt.store.get(mid)["state"] == "delivered"
        assert state["a"]["startup_mids"] == [mid]
