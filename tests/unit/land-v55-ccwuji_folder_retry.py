"""The ccwuji folder lock waits without masking other errors."""
import importlib
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_folder_retry_unit")


@pytest.mark.parametrize("case", ["busy", "oplog-held", "join-held", "refused", "other-lock", "non-json", "value-error",
                                  "oplog-failed", "git-failed"])
def test_ccwuji_folder_retry(monkeypatch, capsys, case):
    error = ValueError("bad value") if case == "value-error" else cl.codeteam_jj.JjError("folder busy")
    if case != "value-error":
        error.answer = None if case == "non-json" else {
            "verb": "folder", "ok": False,
            "outcome": "busy", "exit": 4,
            "lines": ["ref moved" if case in ("refused", "other-lock") else
                      "the lock /repo/.git/wuji/locks/join-app.lock is held by pid 4242 on host h; nothing ran"
                      if case == "join-held" else
                      "the lock /repo/.git/wuji/locks/oplog.lock is held by pid 4242 on mac "
                      "for op K since 1 (unix seconds); nothing ran" if case == "oplog-held" else
                      "the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242 on mac"]}
    if case in ("oplog-failed", "git-failed"):
        error.answer = {"outcome": "failed", "exit": 5, "lines": [
            "the op log's lock: /repo/.git/wuji/locks/oplog.lock is held by pid 4242 on mac "
            "for op K since 1 (unix seconds)" if case == "oplog-failed" else "git could not be run"]}
    waiting = case in ("busy", "oplog-held", "join-held", "oplog-failed")
    refusals = 1 if case == "join-held" else 2
    attempt = Mock(side_effect=[error] * refusals + ["made"] if waiting else [error])
    sleep = Mock()
    monkeypatch.setattr(cl, "time", SimpleNamespace(sleep=sleep))

    if waiting:
        try:
            result = cl.ccwuji_folder_retry(attempt, "request folder")
        except cl.codeteam_jj.JjError as exc:
            result = exc
        assert result == "made"
        assert attempt.call_count == refusals + 1 and sleep.call_count == refusals
        lines = capsys.readouterr().err.splitlines()
        assert len(lines) == 1 and "request folder" in lines[0] and "pid 4242" in lines[0]
        lock = "join-app.lock" if case == "join-held" else (
            "oplog.lock" if case in ("oplog-held", "oplog-failed") else "folders.lock")
        assert lock in lines[0]
    else:
        with pytest.raises(type(error)) as raised:
            cl.ccwuji_folder_retry(attempt, "request folder")
        assert raised.value is error
        assert attempt.call_count == 1 and sleep.call_count == 0
        assert capsys.readouterr().err == ""


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
