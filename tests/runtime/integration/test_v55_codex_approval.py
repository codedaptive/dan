import hashlib
import json
import shlex
import shutil
import tomllib
from pathlib import Path

import pytest

from dan.adapters.team import LegacySeats
from dan.program.session import runtime_ports
from dan.runtime.init.codex_approval import codex_approval
from dan.runtime.session import Session
from dan.manifest.install_record import install_record


@pytest.mark.parametrize("existing,all_in_root,binary", [
    pytest.param(False, False, "/opt/test/bin/codex", id="fresh-config"),
    pytest.param(True, False, "/opt/test/bin/codex", id="existing-config"),
    pytest.param(False, True, "/opt/test/bin/codex", id="fresh-config-all-in-root"),
    pytest.param(False, False, "bin/codex", id="relative-codex-path"),
])
@pytest.mark.parametrize("recorded", [None, "0" * 64], ids=["missing", "stale"])
def test_codex_approval(tmp_path, monkeypatch, capsys, recorded, existing, all_in_root, binary):
    host = tmp_path / "host"
    host.mkdir()
    monkeypatch.setenv("HOME", str(host))
    monkeypatch.setenv("DAN_TEST_TOKEN", "secret-value-not-for-display")
    checkout = tmp_path / "tools"
    hooks_source = Path(__file__).resolve().parents[3] / "share" / "claude-hooks"
    shutil.copytree(hooks_source, checkout / "share" / "claude-hooks")
    ports = runtime_ports(checkout=checkout)
    session = Session(ports)
    root = tmp_path / "team root"
    paths = root if all_in_root else tmp_path
    manifest = tmp_path / "alpha.toml"
    manifest.write_text(
        f'product = "alpha"\nrepo = "{paths / "repo" / "alpha"}"\nbase = "main"\n'
        f'worktree_root = "{root}"\nharness = "codex"\nmodel = "gpt-5.4"\neffort = "high"\n'
        f'[[assistants]]\nname = "designer"\nhome = "{paths / "assistant cwd"}"\n'
    )
    t = session.Team(manifest)
    team = {"product": "alpha", "lanes": {"runtime": {"path": ".", "workdir": str(paths / "lane cwd")}}}
    t.repo.mkdir(parents=True)
    (t.home / "roles").mkdir(parents=True)
    for seat in [*t.staff(), *team["lanes"]]:
        (t.home / "roles" / f"{seat}.md").write_text(f"Role for {seat}.\n")
    host_config = host / ".codeteam"
    host_config.mkdir()
    (host_config / "codex-launch-policy.toml").write_text(
        'model_provider = "example"\n[model_providers.example]\n'
        'name = "Example"\nenv_key = "DAN_TEST_TOKEN"\n'
    )
    install = host_config / "install.toml"
    install.write_text(
        f'[harness]\ncodex = true\n[codex]\npath = "{binary}"\nversion = "0.179.0"\n'
        + (f'[codex.hooks_sha256]\nalpha = "{recorded}"\n' if recorded else "")
    )
    original_install = install.read_bytes()
    codex_home = t.home / "codex-home"
    config = codex_home / "config.toml"
    extra_projects = "".join(
        f'\n[projects.{json.dumps(str(path))}]\ntrust_level = "trusted"\n'
        for path in (t.session_dir("orc"), tmp_path / "unrelated trusted path")
    )
    if existing:
        config.parent.mkdir(parents=True)
        config.write_text('personality = "pragmatic"\n' + extra_projects)
    for version, data in (("9.0.0", b'older'), ("10.0.0", b'{}')):
        hooks = codex_home / "plugins" / "cache" / "ccdan@dan-alpha" / version / "hooks" / "hooks.json"
        hooks.parent.mkdir(parents=True)
        hooks.write_bytes(data)

    if binary == "bin/codex":
        with pytest.raises(BaseException) as stopped:
            codex_approval(session, t, team)
        assert isinstance(stopped.value, SystemExit), type(stopped.value).__name__
        captured = capsys.readouterr()
        output = captured.out + captured.err + str(stopped.value)
        assert "hand step" in output
        assert "[codex] path must be absolute" in output
        assert "Traceback" not in output
        return

    with pytest.raises(SystemExit) as stopped:
        codex_approval(session, t, team)
    assert not (t.home / "codex").exists()
    assert stopped.value.code
    output = capsys.readouterr().out + str(stopped.value)
    assert "DAN_TEST_TOKEN" in output
    assert "secret-value-not-for-display" not in output
    assert "--dangerously-bypass-hook-trust" not in output
    assert f"CODEX_HOME={shlex.quote(str(codex_home))}" in output
    commands = [shlex.split(line.strip()) for line in output.splitlines()
                if "/opt/test/bin/codex" in line]
    assert any(
        words[words.index("/opt/test/bin/codex") + 1:] == [
            "-C", str(t.root), "-p", "dan-alpha-approval", "-m", "gpt-5.4",
            "-s", "danger-full-access", "-a", "never",
        ]
        for words in commands if "/opt/test/bin/codex" in words
    )
    profiles = codex_home / "profiles"
    seat_profiles = [p for p in profiles.glob("dan-alpha-orc-*.toml")]
    assert len(seat_profiles) == 1
    assert seat_profiles[0].read_bytes() == (
        b'developer_instructions = "Role for orc.\\n"\n'
        b'model_reasoning_effort = "high"\n'
        b'[plugins]\n[plugins."ccdan@dan-alpha"]\nenabled = true\n'
    )
    if not existing:
        assert config.read_bytes() == (
            b'model_provider = "example"\n[model_providers]\n[model_providers.example]\n'
            b'name = "Example"\nenv_key = "DAN_TEST_TOKEN"\n'
        )

    installed_hooks = codex_home / "plugins" / "cache" / "ccdan@dan-alpha" / "10.0.0" / "hooks" / "hooks.json"
    hook_events = json.loads(installed_hooks.read_bytes())["hooks"]
    for event, hook, arg in (
        ("SessionStart", "zone-guard.py", "start"),
        ("PreToolUse", "zone-guard.py", "pretool"),
        ("SubagentStop", "zone-guard.py", "subagent-stop"),
    ):
        commands = [item["command"] for group in hook_events[event] for item in group["hooks"]]
        assert any(hook in command and arg in shlex.split(command) for command in commands)

    approval = codex_home / "dan-alpha-approval.config.toml"
    assert approval.read_bytes() == b'[plugins]\n[plugins."ccdan@dan-alpha"]\nenabled = true\n'
    with approval.open("ab") as profile:
        profile.write(
            b'\n[tui]\nnotifications = true\n'
            b'[hooks.state."ccdan@dan-alpha:one"]\ntrusted = true\n'
            b'[hooks.state."ccdan@dan-beta:other"]\ntrusted = true\n'
        )
    codex_approval(session, t, team)
    result = tomllib.loads(config.read_text())
    assert result["hooks"] == {"state": {"ccdan@dan-alpha:one": {"trusted": True}}}
    assert result["tui"] == {"notifications": True}
    expected_projects = {
        str(path): {"trust_level": "trusted"}
        for path in (root, paths / "repo" / "alpha", paths / "assistant cwd", paths / "lane cwd")
    }
    assert result["projects"] == expected_projects
    if existing:
        assert result["personality"] == "pragmatic"
    saved = tomllib.loads(install.read_text())
    assert saved["codex"]["path"] == "/opt/test/bin/codex"
    assert saved["codex"]["version"] == "0.179.0"
    assert saved["codex"]["hooks_sha256"]["alpha"] == hashlib.sha256(installed_hooks.read_bytes()).hexdigest()
    if all_in_root:
        session.save_json(t.team_file, team)
        record = install_record(files=ports.files, team="alpha")
        seats = LegacySeats(session, t, install_record=record, hooks_sha256=record["hooks_sha256"])
        snapshot = seats.snapshot("orc")
        assert snapshot == str(seat_profiles[0])
        assert seats.team_config == str(config)
        argv = ["/opt/test/bin/codex", "--no-daemon", "-C", str(t.repo), "-p", seat_profiles[0].stem,
                "-m", "gpt-5.4", "-s", "danger-full-access", "-a", "never"]
        assert seats.check_codex_launch(
            "orc", argv, {"CODEX_HOME": str(codex_home)}, snapshot=snapshot,
            policy=seats.policy, team_config=seats.team_config, seat="orc", effort="high",
        ) is None

    with config.open("a") as current:
        current.write(extra_projects)
    codex_approval(session, t, team)
    assert tomllib.loads(config.read_text())["projects"] == expected_projects

    install.write_bytes(original_install)
    capsys.readouterr()
    with pytest.raises(SystemExit) as stopped_again:
        codex_approval(session, t, team)
    assert stopped_again.value.code
    assert approval.read_bytes() == b'[plugins]\n[plugins."ccdan@dan-alpha"]\nenabled = true\n'
    pending = codex_home / "dan-alpha-approval.sha256"
    assert pending.read_text() == hashlib.sha256(installed_hooks.read_bytes()).hexdigest()
    output = capsys.readouterr().out + str(stopped_again.value)
    assert f"CODEX_HOME={shlex.quote(str(codex_home))}" in output
    commands = [shlex.split(line.strip()) for line in output.splitlines()
                if "/opt/test/bin/codex" in line]
    assert any(
        words[words.index("/opt/test/bin/codex") + 1:] == [
            "-C", str(t.root), "-p", "dan-alpha-approval", "-m", "gpt-5.4",
            "-s", "danger-full-access", "-a", "never",
        ]
        for words in commands if "/opt/test/bin/codex" in words
    )
    with pytest.raises(SystemExit) as still_stopped:
        codex_approval(session, t, team)
    assert still_stopped.value.code


def test_codex_approval_claude_team_unchanged(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    session = Session(runtime_ports())
    manifest = tmp_path / "claude.toml"
    manifest.write_text(f'product = "alpha"\nrepo = "{tmp_path / "repo"}"\nbase = "main"\nworktree_root = "{tmp_path / "team"}"\n')
    t = session.Team(manifest)
    codex_approval(session, t, {"product": "alpha", "lanes": {}})
    assert not (t.home / "codex").exists()
    assert not (t.home / "codex-home").exists()
    assert not (tmp_path / ".codeteam" / "install.toml").exists()
