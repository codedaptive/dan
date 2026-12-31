# codechi:test zit
from pathlib import Path

import pytest

from dan.adapters.ccjin import Ccjin
from dan.model.errors import JinError
from dan.model.process import Result


class ScriptedProc:
    def run(self, argv, *, stdout_log=None, stderr_log=None, **_):
        if argv[0] == "ccting":
            return Result(0)
        Path(stdout_log).write_bytes(b"")
        if stderr_log is not None:
            Path(stderr_log).write_bytes(b"jin refused: boom\n")
        return Result(2)


def test_tests_for_reports_stderr(tmp_path):
    with pytest.raises(JinError, match="jin refused: boom"):
        Ccjin(ScriptedProc(), "ccjin").tests_for(tmp_path, ["a.py"])
