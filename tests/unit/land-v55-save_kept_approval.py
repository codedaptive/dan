"""save_kept_approval's record and line. The unchanged re-record is zone/tests/integration/land-v55-seat.py's
test_approve_rerecords_empty_interdiff, through cmd_approve."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_save_kept_approval", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.mark.parametrize("kept,moved,how,output", [
    (("re-record-fix", "R"), False, "re-record-fix", "re-recorded id C (only the recorded fix since R)\n"),
    (("re-record", "A"), True, "re-record", "re-recorded id C (moved, no change since A)\n"),
    (("re-record-fix", "R"), True, "re-record-fix", "re-recorded id C (moved, only the recorded fix since R)\n"),
], ids=["fix", "moved-unchanged", "moved-fix"])
def test_save_kept_approval(monkeypatch, capsys, kept, moved, how, output):
    team = SimpleNamespace(repo=Path("repo"))
    monkeypatch.setattr(cl, "save_approval", Mock())
    cl.save_kept_approval(team, "app", "id", "C", kept, "A", moved=moved)
    cl.save_approval.assert_called_once_with(team, "app", "C", how, "A")
    assert capsys.readouterr().out == output


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
