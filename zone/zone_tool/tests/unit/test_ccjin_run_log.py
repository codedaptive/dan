from datetime import datetime
import json
import re
import subprocess
from types import SimpleNamespace

import pytest

import zone_tool.ccjin_json as ccjin_json_module
from zone_tool.ccjin_run_log import ccjin_run_log


@pytest.mark.parametrize("words,answer,ledger,zone,expected,warning", [
    pytest.param(["run", "pkg-test"], {"exit": 0, "saved": {"runs_made": 1, "runs_answered": 0}},
                 "set", " /pkg/ ", {"zone": "pkg", "words": ["run", "pkg-test"], "exit": 0,
                                   "runs_made": 1, "runs_answered": 0}, False, id="both-saved-fields"),
    pytest.param(["run", "pkg-test"], {"exit": 0, "saved": {"runs_made": 2}},
                 "set", None, {"zone": ".", "words": ["run", "pkg-test"], "exit": 0, "runs_made": 2},
                 False, id="only-runs-made"),
    pytest.param(["run", "pkg-test"], {"exit": 1, "error": "broken"},
                 "set", "pkg", {"zone": "pkg", "words": ["run", "pkg-test"], "exit": 1, "error": "broken"},
                 False, id="no-saved-error"),
    pytest.param(["status", "pkg"], {"exit": 0}, "set", "pkg", None, False, id="status"),
    pytest.param(["run", "pkg-test"], {"exit": 0}, "unset", "pkg", None, True, id="ledger-unset"),
    pytest.param(["run", "pkg-test"], {"exit": 0}, "blank", "pkg", None, True, id="ledger-blank"),
    pytest.param(["run", "pkg-test"], {"exit": 0}, "file", "pkg", None, True, id="write-failure"),
])
def test_ccjin_run_log(tmp_path, monkeypatch, capsys, words, answer, ledger, zone, expected, warning):
    ledger_root = tmp_path / "ledger"
    if ledger == "file":
        ledger_root.write_text("not a directory")
    if ledger == "unset":
        monkeypatch.delenv("CODETEAM_LEDGER_ROOT", raising=False)
    else:
        monkeypatch.setenv("CODETEAM_LEDGER_ROOT", "  " if ledger == "blank" else str(ledger_root))
    if zone is None:
        monkeypatch.delenv("CODETEAM_ZONE", raising=False)
    else:
        monkeypatch.setenv("CODETEAM_ZONE", zone)
    calls = []

    def call(root, received):
        calls.append((root, received))
        return answer

    assert ccjin_run_log(tmp_path, words, call=call) is answer
    assert calls == [(tmp_path, words)]
    output = capsys.readouterr()
    assert output.out == ""
    assert len(output.err.splitlines()) == int(warning)
    log = ledger_root / "ledger" / "reports" / "ccjin-runs.jsonl"
    if expected is None:
        assert not log.exists()
        assert not list(tmp_path.rglob("ccjin-runs.jsonl"))
    else:
        assert log.exists()
        lines = log.read_text().splitlines()
        assert len(lines) == 1
        row = json.loads(lines[0])
        timestamp = row.pop("time")
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})", timestamp)
        parsed = datetime.fromisoformat(timestamp)
        assert parsed.utcoffset() is not None
        assert parsed.microsecond == 0
        assert row == expected


@pytest.mark.parametrize("answer,line_count,expected", [
    pytest.param({"verb": "run", "error": "not checked out", "paths": ["LICENSE", "validation/jin"],
                  "checks_by_path": {"LICENSE": ["pkg-test"], "validation/jin": ["pkg-test"]}, "exit": 2}, 25,
                 {"stderr": ["line-6", "line-7", "line-8", "line-9", "line-10", "line-11", "line-12", "line-13",
                             "line-14", "line-15", "line-16", "line-17", "line-18", "line-19", "line-20", "line-21",
                             "line-22", "line-23", "line-24", "line-25"],
                  "error": "not checked out", "paths": ["LICENSE", "validation/jin"]}, id="not-checked-out-paths"),
    pytest.param({"verb": "run", "error": "not checked out", "check": "pkg-test", "path": "LICENSE", "exit": 2,
                  "next": "ccwuji folder widen LICENSE"}, 0,
                 {"error": "not checked out", "path": "LICENSE"}, id="not-checked-out-path"),
    pytest.param({"verb": "run", "error": "broken", "reason": "ccwuji failed", "exit": 5, "next": ""}, 0,
                 {"error": "broken", "reason": "ccwuji failed"}, id="broken-no-stderr"),
    pytest.param({"verb": "run", "checks": [], "exit": 1, "next": ""}, 3,
                 {"stderr": ["line-1", "line-2", "line-3"]}, id="failure-three-lines"),
    pytest.param({"verb": "run", "checks": [], "error": "ignored", "path": "ignored", "paths": ["ignored"],
                  "reason": "ignored", "exit": 0, "next": ""}, 3, {}, id="success-no-details"),
])
def test_ccjin_run_log_stderr(tmp_path, monkeypatch, capsys, answer, line_count, expected):
    def fake_run(argv, **kwargs):
        kwargs["stderr"].write("".join(f"line-{n}\n" for n in range(1, line_count + 1)))
        return SimpleNamespace(stdout=json.dumps(answer))

    def fake_popen(argv, **kwargs):
        assert kwargs["stderr"] != subprocess.PIPE, "stderr must be an open file passed to subprocess.run"

    monkeypatch.setattr(ccjin_json_module, "subprocess", SimpleNamespace(
        run=fake_run, Popen=fake_popen, PIPE=subprocess.PIPE))
    monkeypatch.setenv("CODETEAM_LEDGER_ROOT", str(tmp_path))

    assert ccjin_run_log(tmp_path, ["run", "pkg-test"]) == answer

    log = tmp_path / "ledger" / "reports" / "ccjin-runs.jsonl"
    row = json.loads(log.read_text())
    assert {key: row[key] for key in ("stderr", "error", "path", "paths", "reason") if key in row} == expected
    assert capsys.readouterr().err.splitlines() == [f"line-{n}" for n in range(1, line_count + 1)]
