import json
import re
from datetime import datetime

import pytest
from dan.zone.ccjin_run_log import ccjin_run_log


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
def test_ccjin_run_log(zone_ports, tmp_path, capsys, words, answer, ledger, zone, expected, warning):
    ledger_root = tmp_path / "ledger"
    if ledger == "file":
        zone_ports.files.write_atomic(ledger_root, "not a directory")
    if ledger == "unset":
        zone_ports.env.pop("CODETEAM_LEDGER_ROOT", None)
    else:
        zone_ports.env["CODETEAM_LEDGER_ROOT"] = "  " if ledger == "blank" else str(ledger_root)
    if zone is None:
        zone_ports.env.pop("CODETEAM_ZONE", None)
    else:
        zone_ports.env["CODETEAM_ZONE"] = zone
    calls = []

    def call(root, received):
        calls.append((root, received))
        return answer

    assert ccjin_run_log(tmp_path, words, call=call, ports=zone_ports) is answer
    assert calls == [(tmp_path, words)]
    output = capsys.readouterr()
    assert output.out == ""
    assert len(output.err.splitlines()) == int(warning)
    log = ledger_root / "ledger" / "reports" / "ccjin-runs.jsonl"
    if expected is None:
        assert not zone_ports.files.exists(log)
        assert not [name for name in zone_ports.files.list_folder(tmp_path) if name == "ccjin-runs.jsonl"]
    else:
        assert zone_ports.files.exists(log)
        lines = zone_ports.files.read_text(log).splitlines()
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
def test_ccjin_run_log_stderr(zone_ports, tmp_path, monkeypatch, capsys, answer, line_count, expected):
    def answer_with_errors(root, words, *, env, tail):
        assert tail
        return answer, "", "".join(f"line-{n}\n" for n in range(1, line_count + 1))

    monkeypatch.setattr(zone_ports.jin, "answer", answer_with_errors)
    zone_ports.env["CODETEAM_LEDGER_ROOT"] = str(tmp_path)

    assert ccjin_run_log(tmp_path, ["run", "pkg-test"], ports=zone_ports) == answer

    log = tmp_path / "ledger" / "reports" / "ccjin-runs.jsonl"
    row = json.loads(zone_ports.files.read_text(log))
    assert {key: row[key] for key in ("stderr", "error", "path", "paths", "reason") if key in row} == expected
    assert capsys.readouterr().err.splitlines() == [f"line-{n}" for n in range(1, line_count + 1)]
