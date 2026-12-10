"""The ccwuji folder lock waits without masking other errors."""
import importlib
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_folder_retry_unit")


@pytest.mark.parametrize("case", ["busy", "oplog-held", "refused", "other-lock", "non-json", "value-error"])
def test_ccwuji_folder_retry(monkeypatch, capsys, case):
    error = ValueError("bad value") if case == "value-error" else cl.codeteam_jj.JjError("folder busy")
    if case != "value-error":
        error.answer = None if case == "non-json" else {
            "verb": "folder", "ok": False,
            "outcome": "refused" if case == "refused" else "busy",
            "exit": 3 if case == "refused" else 4,
            "lines": ["ref moved" if case == "other-lock" else
                      "the lock /repo/.git/wuji/locks/oplog.lock is held by pid 4242 on mac "
                      "for op K since 1 (unix seconds); nothing ran" if case == "oplog-held" else
                      "the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242 on mac"]}
    attempt = Mock(side_effect=[error, error, "made"] if case in ("busy", "oplog-held") else [error])
    sleep = Mock()
    monkeypatch.setattr(cl, "time", SimpleNamespace(sleep=sleep))

    if case in ("busy", "oplog-held"):
        assert cl.ccwuji_folder_retry(attempt, "request folder") == "made"
        assert attempt.call_count == 3 and sleep.call_count == 2
        lines = capsys.readouterr().err.splitlines()
        assert len(lines) == 1 and "request folder" in lines[0] and "pid 4242" in lines[0]
        assert ("oplog.lock" if case == "oplog-held" else "folders.lock") in lines[0]
    else:
        with pytest.raises(type(error)) as raised:
            cl.ccwuji_folder_retry(attempt, "request folder")
        assert raised.value is error
        assert attempt.call_count == 1 and sleep.call_count == 0
        assert capsys.readouterr().err == ""


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
