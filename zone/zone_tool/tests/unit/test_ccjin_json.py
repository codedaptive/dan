import os
import stat
import subprocess
from types import SimpleNamespace

import pytest

import zone_tool.ccjin_json as ccjin_json_module


@pytest.mark.parametrize("words,verb", [
    (["status", "x"], "status"),
    (["run", "pkg-test"], "run"),
])
def test_ccjin_json_missing_binary(tmp_path, monkeypatch, capsys, words, verb):
    missing = tmp_path / "no-ccjin"
    monkeypatch.setenv("ZONE_CCJIN", str(missing))

    def fake(*args, **kwargs):
        raise FileNotFoundError(f"[Errno 2] No such file or directory: '{missing}'")

    monkeypatch.setattr(ccjin_json_module, "subprocess", SimpleNamespace(run=fake, PIPE=subprocess.PIPE))
    try:
        answer = ccjin_json_module.ccjin_json(tmp_path, words)
    except OSError as error:
        assert False, f"ccjin_json raised instead of returning an error: {error}"
    reason = answer.pop("reason")
    assert answer == {"verb": verb, "error": "broken", "exit": 2, "next": ""}
    assert reason.startswith("ccjin could not start: ")
    assert str(missing) in reason
    assert capsys.readouterr().err.splitlines() == [reason]


@pytest.mark.parametrize("words,argv", [
    (["status", "--level", "unit", "pkg-test"], ["status", "--level", "unit", "pkg-test", "--json"]),
    (["run", "--", "bash", "pkg/check.sh"], ["run", "--json", "--", "bash", "pkg/check.sh"]),
])
def test_ccjin_json_flag_place(tmp_path, monkeypatch, words, argv):
    # --json after a `--` would reach the command run as a check, not ccjin.
    monkeypatch.setenv("ZONE_CCJIN", "ccjin")
    seen = []

    def fake(args, **kwargs):
        seen.append(args)
        return SimpleNamespace(stdout='{"verb": "run", "exit": 0}')

    monkeypatch.setattr(ccjin_json_module, "subprocess", SimpleNamespace(run=fake, PIPE=subprocess.PIPE))
    ccjin_json_module.ccjin_json(tmp_path, words)
    assert seen == [["ccjin", *argv]]


@pytest.mark.parametrize("timeout,reason", [
    pytest.param(1, "ccjin status did not answer within 1 s", id="integer"),
    pytest.param(2.5, "ccjin status did not answer within 2.5 s", id="fractional"),
])
def test_ccjin_json_timeout(tmp_path, monkeypatch, capsys, timeout, reason):
    outputs, killed = [], []
    monkeypatch.setenv("ZONE_CCJIN", "ccjin")

    class Process:
        pid = 12345

        def wait(self, timeout=None):
            raise subprocess.TimeoutExpired("ccjin", timeout)

    def popen(argv, **kwargs):
        for name in ("stdout", "stderr"):
            stream = kwargs[name]
            assert hasattr(stream, "fileno") and stat.S_ISREG(os.fstat(stream.fileno()).st_mode), f"{name} is not a regular file"
        outputs.append(kwargs["stdout"])
        return Process()

    monkeypatch.setattr(ccjin_json_module, "subprocess", SimpleNamespace(
        Popen=popen, PIPE=subprocess.PIPE, TimeoutExpired=subprocess.TimeoutExpired))
    monkeypatch.setattr(ccjin_json_module.os, "killpg", lambda pid, sig: killed.append((pid, sig)))
    monkeypatch.setattr(ccjin_json_module.os, "kill", lambda pid, sig: killed.append((pid, sig)))
    answer = ccjin_json_module.ccjin_json(tmp_path, ["status", "pkg"], timeout=timeout)
    assert answer == {"verb": "status", "error": "broken", "reason": reason, "exit": 2, "next": ""}
    assert capsys.readouterr().err == reason + "\n"
    assert killed == []
    assert len(outputs) == 1
