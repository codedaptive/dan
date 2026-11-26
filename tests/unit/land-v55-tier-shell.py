import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_tier_shell", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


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
    with patch.object(cl.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run:
        if remote is None:
            with pytest.raises(SystemExit):
                cl.ssh({"host": "tier-host", **extra}, "cat > ~/x && echo ok", timeout=timeout, input=payload)
            run.assert_not_called()
            if extra["shell"] == "cmd":
                err = capsys.readouterr().err
                assert "tier-host" in err and "cmd" in err
            return
        cl.ssh({"host": "tier-host", **extra}, "cat > ~/x && echo ok", timeout=timeout, input=payload)
    limit = ["/usr/bin/timeout", "12"] if timeout else []
    assert run.call_args.args[0] == [cl.OWN, *limit, "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "-o", "ServerAliveInterval=30", "tier-host", remote]
    assert run.call_args.kwargs["input"] == stdin


@pytest.mark.parametrize("extra,receive", [
    pytest.param({}, [], id="plain"),
    pytest.param({"shell": "wsl", "toolchain_fp": "pinned"}, ["--receive-pack=wsl.exe -d Ubuntu-24.04 -- git-receive-pack"], id="wsl-default"),
    pytest.param({"shell": "wsl", "distro": "Debian", "toolchain_fp": "pinned"}, ["--receive-pack=wsl.exe -d Debian -- git-receive-pack"], id="wsl-debian"),
    pytest.param({"shell": "cmd"}, None, id="unknown-refused"),
])
def test_tier_shell_push(extra, receive):
    team = SimpleNamespace(repo="/repo")
    h = "0123456789abcdef"
    with patch.object(cl, "git", return_value=SimpleNamespace(returncode=1, stderr="x")) as git:
        if receive is None:
            with pytest.raises(SystemExit):
                cl.check_at(team, {"host": "tier-host", "path": "/clone", **extra}, h, "unit")
            git.assert_not_called()
            return
        result = cl.check_at(team, {"host": "tier-host", "path": "/clone", **extra}, h, "unit")
    assert result["result"] == "error"
    assert git.call_args.args == ("/repo", "push", "-q", "--force", "--no-verify", *receive, "tier-host:/clone", "0123456789abcdef:refs/codeteam/check/0123456789ab")


@pytest.mark.parametrize("tier,pin", [
    pytest.param({"host": "tier-host", "shell": "wsl", "toolchain": ["echo one"],
                  "toolchain_fp": "0123456789abcdef"}, "0123456789abcdef", id="pinned-wsl"),
])
def test_toolchain_fp_wsl_pin(tier, pin):
    with patch.object(cl.subprocess, "run", return_value=SimpleNamespace(stdout=b"one\n", returncode=0)) as run:
        assert cl.toolchain_fp(tier) == pin
    run.assert_not_called()


@pytest.mark.parametrize("tier", [
    pytest.param({"host": "tier-host", "path": "/clone", "shell": "wsl", "toolchain": ["echo one"]},
                 id="unpinned-wsl"),
])
def test_check_at_wsl_unpinned(tier):
    with patch.object(cl.subprocess, "run", return_value=SimpleNamespace(stdout="fedcba9876543210\n", returncode=0)) as run, \
         patch.object(cl, "git", return_value=SimpleNamespace(returncode=1, stderr="x")) as git:
        result = cl.check_at(SimpleNamespace(repo="/repo"), tier, "0123456789abcdef", "unit")
    assert result["result"] == "toolchain"
    assert len(result["detail"].splitlines()) == 1
    assert "fedcba9876543210" in result["detail"]
    git.assert_not_called()
    assert run.call_args.args[0][-1] == "wsl.exe -d Ubuntu-24.04 -- bash -l -s"
    assert "cd /clone" in run.call_args.kwargs["input"]
    assert "sh -c" in run.call_args.kwargs["input"]
    assert "echo one" in run.call_args.kwargs["input"]
    assert "| shasum | cut -c1-16" in run.call_args.kwargs["input"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
