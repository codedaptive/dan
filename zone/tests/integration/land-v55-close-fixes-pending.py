"""Pending publish fixes survive a partial findings update."""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP") != "integration",
    reason="zone integration test",
)

ROOT = Path(__file__).resolve().parents[3]
loader = importlib.machinery.SourceFileLoader("cl_close_pending", str(ROOT / "bin" / "codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_retry_after_partial_update_preserves_pending_fixes(tmp_path, monkeypatch):
    team = SimpleNamespace(dir=tmp_path)
    (tmp_path / "findings").mkdir()
    cl.save_findings(team, "f", [{"id": "f#1", "state": "open"}, {"id": "f#2", "state": "open"}])
    path = team.dir / cl.FIXES_FILE
    path.write_text(json.dumps({"change": ["f#1", "f#2"], "other": ["f#3"]}))
    real_update = cl.update_finding
    failed = []

    def update(team, fid, **fields):
        if fid == "f#2" and not failed:
            failed.append(fid)
            raise OSError("update failed")
        real_update(team, fid, **fields)

    monkeypatch.setattr(cl, "update_finding", update)
    with pytest.raises(OSError, match="update failed"):
        cl.close_fixes(team, "change")
    assert json.loads(path.read_text()).get("change") == ["f#1", "f#2"]
    assert cl.close_fixes(team, "change") == ["f#2"]
    assert cl.find_finding(team, "f#2")["state"] == "closed"
    assert cl.find_finding(team, "f#2")["fixed_by"] == "change"
    assert json.loads(path.read_text()) == {"other": ["f#3"]}


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
