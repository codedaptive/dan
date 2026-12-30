# codechi:test zit
import hashlib
import json
import shlex
import uuid
from dataclasses import replace
from functools import partial
from inspect import signature
from shlex import quote, split
from unittest.mock import Mock

import pytest
from codeteam2.program import open_team
from dan.failures.parse_fault_line import parse_fault_line
from dan.manifest.codex_policy import CodexPolicy
from dan.model.harness import Harness, Selection
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path
from dan.program.session import open_session, runtime_ports
from dan.runtime.codex_launch_argv import codex_launch_argv
from dan.runtime.codex_profile_write import codex_profile_write
from dan.team.team import Team
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_codex import codex_version_stand_in, install_record_stand_in, thread_record_stand_in
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing.team import SAVE_PUSH_OFF
from loop_support import make_runtime


@pytest.mark.parametrize("thread_id", [None, "thread-recorded"], ids=["fresh", "thread"])
def test_write_launch_script_codex_argv(tmp_path, team_inputs, monkeypatch, thread_id):
    monkeypatch.setenv("DAN_CLIPROXY_API_KEY", "synthetic-secret-value")
    cwd = tmp_path / "folder with spaces"
    team = Team(*team_inputs(tmp_path, manifest={"lanes": [{"name": "alpha", "path": ".", "workdir": str(cwd)}],
                                                "env": {"LAUNCH_EXAMPLE": "sample value"}}), SAVE_PUSH_OFF)
    argv = ["/synthetic bin/codex", "-C", str(cwd), "-p", "profile name", "-m", "test-model"]
    if thread_id:
        argv[1:1] = ["resume", thread_id]
    path, sid = team.write_launch_script(team.session("alpha"), resume_sid="claude-old-sid",
                                         mail="synthetic first mail", first_prompt="synthetic first prompt",
                                         exec_argv=argv, thread_id=thread_id,
                                         codex_home=str(tmp_path / "resolved codex home"))
    script = team.ports.files.read_text(path)
    lines = script.splitlines()
    assert shlex.split(next(line for line in lines if line.startswith("cd ")).split(" || ")[0]) == ["cd", str(cwd)]
    assert shlex.split(next(line for line in lines if line.startswith("mkdir -p "))) == [
        "mkdir", "-p", str(tmp_path / "workcrews/alpha/scratchpad"),
        str(tmp_path / "workcrews/alpha/ledger/memory/auto")]
    assert f"export CODEX_HOME={quote(str(tmp_path / 'resolved codex home'))}" in lines
    assert ".claude/settings.local.json" not in script
    assert "export LAUNCH_EXAMPLE='sample value'" in lines
    assert shlex.split(next(line for line in lines if line.startswith("exec "))) == ["exec", *argv]
    assert team.ports.files.info(path).mode == 0o755
    assert all(word not in script for word in ("--settings", "--mcp-config", "--add-dir", "--name",
                                                "--append-system-prompt-file", "--session-id", "--resume",
                                                "synthetic first mail", "synthetic first prompt",
                                                "synthetic-secret-value", "claude-old-sid"))
    if thread_id:
        assert sid == "thread-recorded"
    else:
        assert str(uuid.UUID(sid)) == sid
        assert sid != "claude-old-sid"


@pytest.mark.parametrize("harness,thread,case,policy", [
    pytest.param("claude_code", None, "normal", None, id="claude-first-mail"),
    pytest.param("codex", None, "normal", None, id="codex-restart-without-thread"),
    pytest.param("codex", "thread-from-hook", "normal", None, id="codex-restart-with-thread"),
    pytest.param("codex", None, "profile-changed", None, id="codex-profile-changed-during-pane-creation"),
    pytest.param("codex", None, "codex-trust-stale", None, id="codex-trust-stale-during-pane-creation"),
    pytest.param("codex", "thread-from-hook", "seat-resume", None, id="codex-seat-resume"),
    pytest.param("codex", None, "normal", CodexPolicy("fixture-provider", {"env_key": "FIXTURE_API_KEY"}),
                 id="codex-present-policy"),
])
def test_runtime_start_launch_and_mail(tmp_path, team_inputs, harness, thread, case, policy):
    record = install_record_stand_in("/synthetic/codex")
    record["codex_hooks_sha256"] = hashlib.sha256(b'{"hooks":{}}').hexdigest()
    team = Team(*team_inputs(tmp_path, record=record, manifest={
        "model": "gpt-test", "lanes": [{"name": "a", "path": ".", "harness": harness}],
    }), SAVE_PUSH_OFF)
    files, session = team.ports.files, team.session("a")
    files.ensure_folder(session.cwd / ".claude")
    files.ensure_folder(team.home / "roles")
    files.write_text(team.home / "roles" / "a.md", "synthetic role")
    home, codex_home = tmp_path / "home", tmp_path / "custom-codex"
    hooks = codex_home / "plugins/cache/dan-team/ccdan/1.0.0/hooks/hooks.json"
    files.ensure_folder(hooks.parent)
    files.write_text(hooks, '{"hooks":{}}')
    swt = tmp_path / "seat" / "worktree"
    script = team.dir / "launch" / "a.sh"
    files.write_text(script, f"export CODEX_HOME={quote(str(codex_home))}\n"
                             f"export {env_name('CODETEAM_SWT')}={quote(str(swt))}\n")
    if thread:
        files.ensure_folder(swt.parent / "ledger")
        files.write_text(swt.parent / "ledger/ctx-state.thread.json", thread_record_stand_in(thread))
    profile_data = b'developer_instructions = "synthetic role"\n[plugins."ccdan@dan-team"]\nenabled = true\n'
    stem = f"dan-team-a-{hashlib.sha256(profile_data).hexdigest()}"
    files.write_text(codex_home / f"{stem}.config.toml", profile_data.decode())
    team.codex_profile_write = Mock(return_value=codex_home / f"{stem}.config.toml")
    team.read_codex_policy = Mock(return_value=policy)
    team.codex_launch_argv = Mock(return_value=["/synthetic/codex", "synthetic-argv"])
    panes, store = FakeHerdr({}), FakeStore()
    rt = make_runtime(team, log=lambda _: None, herdr=panes, store=store)
    codex_version_stand_in(rt.ports.proc, "/synthetic/codex", b"codex-cli 0.179.0\n")
    rt.ports = replace(rt.ports, files=files, clock=team.ports.clock,
                       child_env=partial(dict, HOME=str(home), FIXTURE_API_KEY="synthetic-secret-value"))
    rt.files, rt.clock = files, team.ports.clock
    mid = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "synthetic queued mail")
    state = {"a": {"sid": "old-claude-sid"}}
    if case == "seat-resume":
        state["a"]["seat_resume"] = "synthetic-key"
    if case in ("profile-changed", "codex-trust-stale"):
        tab_create = panes.tab_create

        def change_profile(*args):
            team.codex_profile_write.assert_called_once()
            result = tab_create(*args)
            if case == "profile-changed":
                files.write_text(codex_home / f"{stem}.config.toml", 'developer_instructions = "changed"\n')
            else:
                files.write_text(hooks, '{"hooks":{"changed":[]}}')
            return result

        panes.tab_create = change_profile
    started = rt.start(session, state, resume=True)
    if case in ("profile-changed", "codex-trust-stale"):
        assert started is False
        assert panes.runs == []
        assert store.get(mid)["state"] == "queued"
        faults = files.read_text(fault_log_path(home)).splitlines()
        assert len(faults) == 1
        fault = parse_fault_line(faults[0])
        assert fault is not None
        assert fault.reason == case
        return
    assert started is True
    text = files.read_text(script)
    assert len(panes.runs) == 1
    if harness == "claude_code":
        assert store.get(mid)["state"] == "delivered"
        assert state["a"]["startup_mids"] == [mid]
        assert "synthetic queued mail" in text
        team.codex_profile_write.assert_not_called()
        team.codex_launch_argv.assert_not_called()
        return
    assert store.get(mid)["state"] == "queued"
    assert state["a"]["startup_mids"] == []
    assert "synthetic queued mail" not in text
    if case == "seat-resume":
        assert [(m["kind"], m["body"], m["state"]) for m in store.pending("a") if m["kind"] == "RUNTIME"] == [
            ("RUNTIME", "/seat-resume synthetic-key", "queued")]
        assert "/seat-resume synthetic-key" not in text
    assert f"export CODEX_HOME={quote(str(codex_home))}" in text.splitlines()
    args, kwargs = team.codex_profile_write.call_args
    profile = signature(codex_profile_write).bind(None, *args, **kwargs).arguments
    assert profile["team"] == "team"
    assert profile["seat"] == "a"
    instructions = profile["developer_instructions"]
    if thread:
        assert instructions == "synthetic role"
    else:
        assert "synthetic role" in instructions
        assert "journal" in instructions.lower() and "transcript" in instructions.lower()
        assert "fixture" in instructions and session.display in instructions
        assert str(tmp_path / "workcrews/a/ledger/reports/handoff.md") in instructions
    assert profile["codex"] == "/synthetic/codex"
    assert profile["folder"] == str(session.cwd)
    assert profile["selection"] == Selection(Harness.CODEX, "gpt-test")
    assert profile["policy"] == policy
    if policy is not None:
        assert profile["environ"]["FIXTURE_API_KEY"] == "synthetic-secret-value"
        assert all(value not in text for value in ("fixture-provider", "FIXTURE_API_KEY", "synthetic-secret-value"))
    assert profile["hooks_file"] == b'{"hooks":{}}'
    assert profile["trusted_hooks_sha256"] == "373f2641a0d8fe47c1802afbf8e88e7f2da218e9befd552a7cf52822754b1d45"
    assert profile["team_root"] == str(team.data.root)
    assert profile["environ"]["CODEX_HOME"] == str(codex_home)
    args, kwargs = team.codex_launch_argv.call_args
    launch = signature(codex_launch_argv).bind(*args, **kwargs)
    launch.apply_defaults()
    assert launch.arguments == {"codex": "/synthetic/codex", "folder": str(session.cwd),
                                "stem": stem, "selection": Selection(Harness.CODEX, "gpt-test"),
                                "thread_id": thread}
    assert split(next(line for line in text.splitlines() if line.startswith("exec "))) == [
        "exec", "/synthetic/codex", "synthetic-argv"]
    assert "old-claude-sid" not in text


@pytest.mark.parametrize("setting,expected_path,expected_version,expected_hash", [
    pytest.param('install_record = "~/team-install.toml"\n', "/team/codex", "2", "b" * 64, id="team-record"),
    pytest.param("", "/host/codex", "1", "a" * 64, id="host-default"),
])
def test_open_team_install_record(tmp_path, monkeypatch, setting, expected_path, expected_version, expected_hash):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", "")
    monkeypatch.setenv("CODETEAM_CLAUDE_BIN", str(tmp_path / "claude"))
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", str(tmp_path / "claude.json"))
    host = tmp_path / ".codeteam" / "install.toml"
    host.parent.mkdir()
    host.write_text('[harness.codex]\npath = "/host/codex"\nversion = "1"\n[codex]\nhooks_sha256 = "' + "a" * 64 + '"\n')
    (tmp_path / "team-install.toml").write_text(
        '[harness.codex]\npath = "/team/codex"\nversion = "2"\n[codex]\nhooks_sha256 = "' + "b" * 64 + '"\n'
    )
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        'product = "fixture"\n'
        f'repo = {json.dumps(str(tmp_path / "repo"))}\n'
        f'worktree_root = {json.dumps(str(tmp_path / "root"))}\n'
        'base = "main"\n[v2]\n' + setting
    )
    session = open_session(runtime_ports(checkout=tmp_path), None)
    record = open_team(manifest, session=session).settings.install_record
    assert record["harness_bin"]["codex"] == {"path": expected_path, "version": expected_version}
    assert record["codex_hooks_sha256"] == expected_hash
