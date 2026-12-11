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

