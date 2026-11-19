import importlib.machinery
import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_save_kept_approval", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.dict(os.environ, SSH_AUTH_SOCK="/tmp/test-agent.sock"), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.mark.parametrize("kept,moved,how,output", [
    (("re-record", "A"), False, "re-record", "re-recorded id C (no change since A)\n"),
    (("re-record-fix", "R"), False, "re-record-fix", "re-recorded id C (only the recorded fix since R)\n"),
    (("re-record", "A"), True, "re-record", "re-recorded id C (moved, no change since A)\n"),
    (("re-record-fix", "R"), True, "re-record-fix", "re-recorded id C (moved, only the recorded fix since R)\n"),
], ids=["unchanged", "fix", "moved-unchanged", "moved-fix"])
def test_save_kept_approval(monkeypatch, capsys, kept, moved, how, output):
    team = SimpleNamespace(repo=Path("repo"))
    monkeypatch.setattr(cl, "save_approval", Mock())
    cl.save_kept_approval(team, "id", "C", kept, "A", moved=moved)
    cl.save_approval.assert_called_once_with(team, "id", "C", how, "A")
    assert capsys.readouterr().out == output


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
