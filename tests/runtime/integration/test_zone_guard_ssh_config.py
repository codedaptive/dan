# codechi:test rit
import json
import os
import subprocess
import sys

import pytest

from zone_guard_scratch_fixtures import HOOK, guard, scratch


@pytest.mark.parametrize("command,refused,token", [
    pytest.param("GIT_TEST_SSH_COMMAND='ssh -F cfg' git --config-env=core.sshCommand=GIT_TEST_SSH_COMMAND fetch",
                 True, "an ssh -F file", id="ssh-config-env-set"),
    pytest.param("git --config-env=core.sshCommand=GIT_TEST_SSH_COMMAND fetch",
                 True, "the guard cannot read the ssh command", id="ssh-config-env-unset"),
    pytest.param("echo x | ssh -F cfg host true", True, "ssh host sh -s < script.sh", id="round2-ssh-config-file"),
    pytest.param("echo x | ssh -o Include=f host true", True, "ssh host sh -s < script.sh", id="round2-ssh-include"),
    pytest.param("echo x | ssh -oInclude=f host true", True, "ssh host sh -s < script.sh", id="round2-ssh-include-attached"),
    pytest.param("ssh -F cfg host sh -s < script.sh", True, "ssh host sh -s < script.sh", id="round2-ssh-config-file-redirect"),
])
def test_ssh_options(guard, command, refused, token):
    guard(command, refused, token)


@pytest.mark.parametrize("config,command,refused", [
    pytest.param("ProxyCommand sh -s\n", "echo x | ssh host true", True, id="round2-home-proxy"),
    pytest.param('Match exec "true"\n', "echo x | ssh host true", True, id="round2-home-match-exec"),
    pytest.param(None, "echo x | ssh host true", False, id="round2-no-home-pipe-control"),
    pytest.param(None, "ssh host sh -s < script.sh", False, id="round2-no-home-file-control"),
])
def test_ssh_home_config(scratch, config, command, refused):
    path = scratch.home / ".ssh/config"
    path.parent.mkdir(exist_ok=True)
    if config is not None:
        path.write_text(config)
    try:
        payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(scratch.repo)}
        env = {**scratch.env, "PYTHONPATH": str(HOOK.parents[2] / "lib")}
        result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                                text=True, capture_output=True, cwd=scratch.repo, env=env)
        log = scratch.home / ".claude/audit/hook-events.log"
        assert not log.exists() or "error_fail_open" not in log.read_text()
        assert result.returncode == (2 if refused else 0), result.stderr
        if refused:
            assert "ssh host sh -s < script.sh" in result.stderr
        else:
            assert result.stderr == ""
    finally:
        path.unlink(missing_ok=True)


def test_ssh_fifo_stdin(scratch, guard):
    fifo = scratch.repo / "fifo.sh"
    os.mkfifo(fifo)
    try:
        guard("ssh host sh -s < fifo.sh", True, "ssh host sh -s < script.sh")
    finally:
        fifo.unlink(missing_ok=True)
