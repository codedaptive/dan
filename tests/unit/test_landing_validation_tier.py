# codechi:test rit
"""Transport, quoting and pin checks through the process port."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from dan.landing.validation import check
from dan.landing.validation import tier as remote_tier
from dan.model.process import Result
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_case
from dan.testing.validation import validation_inputs


@pytest.mark.parametrize("suite", [
    pytest.param("cargo test --workspace", id="manifest-suite"),
    pytest.param(None, id="default-suite"),
])
def test_alpha_cfg_suite(shared_files, suite):
    team, ports = review_case(shared_files)
    team.m["land"] = {"enabled": True}
    ports.python, ports.entry = "python", "/bin/codeteam-land"
    if suite is not None:
        team.cfg["validate"] = {"local": True, "path": str(team.dir / "custom"), "suite": suite}
    result = remote_tier.alpha_cfg(ports, team)
    if suite is not None:
        assert result["suite"] == "cargo test --workspace"
    else:
        assert result["local"] and result["steps"] and result["suite"].endswith(" validate-suite")
        assert Path(result["path"]) == team.dir / "validate"


@pytest.mark.parametrize("extra,timeout,payload,remote,stdin", [
    pytest.param({}, None, "original\n", "cat > ~/x && echo ok", "original\n", id="plain-input"),
    pytest.param({}, 12, None, "cat > ~/x && echo ok", None, id="plain-timeout"),
    pytest.param({"shell": "wsl"}, None, None, "wsl.exe -d Ubuntu-24.04 -- bash -l -s", "cat > ~/x && echo ok", id="wsl-default"),
    pytest.param({"shell": "wsl", "distro": "Debian"}, 12, None, "wsl.exe -d Debian -- bash -l -s", "cat > ~/x && echo ok", id="wsl-debian-timeout"),
    pytest.param({"shell": "wsl"}, None, "line1\nline2\n", "wsl.exe -d Ubuntu-24.04 -- bash -l -s",
                 'f=$(mktemp) || exit 1\ncat > "$f" <<\'CODETEAM_STDIN_EOF\'\nline1\nline2\nCODETEAM_STDIN_EOF\n{ cat > ~/x && echo ok; } < "$f"\nrc=$?\nrm -f "$f"\nexit $rc\n', id="wsl-input"),
    pytest.param({"shell": "wsl"}, None, "line1", "wsl.exe -d Ubuntu-24.04 -- bash -l -s",
                 'f=$(mktemp) || exit 1\ncat > "$f" <<\'CODETEAM_STDIN_EOF\'\nline1\nCODETEAM_STDIN_EOF\n{ cat > ~/x && echo ok; } < "$f"\nrc=$?\nrm -f "$f"\nexit $rc\n', id="wsl-input-no-final-newline"),
    pytest.param({"shell": "wsl"}, None, "", "wsl.exe -d Ubuntu-24.04 -- bash -l -s",
                 'f=$(mktemp) || exit 1\ncat > "$f" <<\'CODETEAM_STDIN_EOF\'\nCODETEAM_STDIN_EOF\n{ cat > ~/x && echo ok; } < "$f"\nrc=$?\nrm -f "$f"\nexit $rc\n', id="wsl-empty-input"),
    pytest.param({"shell": "wsl"}, None, "before\nCODETEAM_STDIN_EOF\nafter\n", None, None, id="wsl-delimiter-refused"),
    pytest.param({"shell": "cmd"}, None, None, None, None, id="unknown-refused"),
    pytest.param({"local": True, "shell": "wsl"}, None, None, None, None, id="local-refused"),
])
def test_tier_shell_ssh(extra, timeout, payload, remote, stdin, capsys):
    ports = validation_inputs()
    ports.proc.programs[ports.own] = lambda invocation: (0, Result(0))
    with patch.object(ports.proc, "run", wraps=ports.proc.run) as run:
        if remote is None:
            with pytest.raises(SystemExit):
                remote_tier.ssh(ports, {"host": "tier-host", **extra}, "cat > ~/x && echo ok", timeout=timeout, input=payload)
            run.assert_not_called()
            if extra["shell"] == "cmd":
                err = capsys.readouterr().err
                assert "tier-host" in err and "cmd" in err
            return
        remote_tier.ssh(ports, {"host": "tier-host", **extra}, "cat > ~/x && echo ok", timeout=timeout, input=payload)
    limit = ["/usr/bin/timeout", "12"] if timeout else []
    assert run.call_args.args[0] == [ports.own, *limit, "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "-o", "ServerAliveInterval=30", "tier-host", remote]
    assert run.call_args.kwargs["stdin"] == (None if stdin is None else stdin.encode())


@pytest.mark.parametrize("extra,receive", [
    pytest.param({}, [], id="plain"),
    pytest.param({"shell": "wsl", "toolchain_fp": "pinned"}, ["--receive-pack=wsl.exe -d Ubuntu-24.04 -- git-receive-pack"], id="wsl-default"),
    pytest.param({"shell": "wsl", "distro": "Debian", "toolchain_fp": "pinned"}, ["--receive-pack=wsl.exe -d Debian -- git-receive-pack"], id="wsl-debian"),
    pytest.param({"shell": "cmd"}, None, id="unknown-refused"),
])
def test_tier_shell_push(extra, receive):
    team = SimpleNamespace(repo="/repo")
    h = "0123456789abcdef"
    ports = validation_inputs(git=Mock(), now=lambda: "now")
    with patch.object(ports, "git", return_value=SimpleNamespace(returncode=1, stderr="x")) as git:
        if receive is None:
            with pytest.raises(SystemExit):
                check.check_at(ports, team, {"host": "tier-host", "path": "/clone", **extra}, h, "unit")
            git.assert_not_called()
            return
        result = check.check_at(ports, team, {"host": "tier-host", "path": "/clone", **extra}, h, "unit")
    assert result["result"] == "error"
    assert git.call_args.args == ("/repo", "push", "-q", "--force", "--no-verify", *receive, "tier-host:/clone", "0123456789abcdef:refs/codeteam/check/0123456789ab")


@pytest.mark.parametrize("tier,pin", [
    pytest.param({"host": "tier-host", "shell": "wsl", "toolchain": ["echo one"],
                  "toolchain_fp": "0123456789abcdef"}, "0123456789abcdef", id="pinned-wsl"),
])
def test_toolchain_fp_wsl_pin(tier, pin):
    ports = validation_inputs()
    assert remote_tier.toolchain_fp(ports, tier) == pin
    assert not ports.proc.processes


@pytest.mark.parametrize("tier", [
    pytest.param({"host": "tier-host", "path": "/clone", "shell": "wsl", "toolchain": ["echo one"]},
                 id="unpinned-wsl"),
])
def test_check_at_wsl_unpinned(tier):
    ports = validation_inputs(git=Mock(), now=lambda: "now")
    ports.proc.programs[ports.own] = lambda invocation: (0, Result(0, b"fedcba9876543210\n"))
    result = check.check_at(ports, SimpleNamespace(repo="/repo"), tier, "0123456789abcdef", "unit")
    assert result["result"] == "toolchain"
    assert len(result["detail"].splitlines()) == 1
    assert "fedcba9876543210" in result["detail"]
    ports.git.assert_not_called()
    process, = ports.proc.processes.values()
    assert process.invocation.argv[-1] == "wsl.exe -d Ubuntu-24.04 -- bash -l -s"
    assert "cd /clone" in process.invocation.stdin.decode()
    assert "sh -c" in process.invocation.stdin.decode()
    assert "echo one" in process.invocation.stdin.decode()
    assert "| shasum | cut -c1-16" in process.invocation.stdin.decode()


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, check, 'git', 'now')


def test_local_toolchain_hash_includes_merged_diagnostics():
    import hashlib

    ports = validation_inputs(env={"PATH": "/custom"})
    ports.proc.programs["sh"] = lambda job: (0, Result(0, b"version\n", b"diagnostic\n"))
    with patch.object(ports.proc, "run", wraps=ports.proc.run) as run:
        actual = remote_tier.toolchain_fp(ports, {"toolchain": ["swift --version", "rustc --version"]})
    assert actual == hashlib.sha1(b"version\ndiagnostic\n").hexdigest()[:16]
    assert run.call_args.kwargs["capture"] == "merged"
    assert run.call_args.args[0] == ["sh", "-c", "swift --version; rustc --version"]
