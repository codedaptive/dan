from datetime import datetime
import json
import re

import pytest

from zone_tool.ccjin_run_log import ccjin_run_log


@pytest.mark.parametrize("words,answer,ledger,zone,expected,warning", [
    pytest.param(["run", "pkg-test"], {"exit": 0, "saved": {"runs_made": 1, "runs_answered": 0}},
                 "set", " /pkg/ ", {"zone": "pkg", "words": ["run", "pkg-test"], "exit": 0,
                                   "runs_made": 1, "runs_answered": 0}, False, id="both-saved-fields"),
    pytest.param(["run", "pkg-test"], {"exit": 0, "saved": {"runs_made": 2}},
                 "set", None, {"zone": ".", "words": ["run", "pkg-test"], "exit": 0, "runs_made": 2},
                 False, id="only-runs-made"),
    pytest.param(["run", "pkg-test"], {"exit": 1, "error": "broken"},
                 "set", "pkg", {"zone": "pkg", "words": ["run", "pkg-test"], "exit": 1},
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
