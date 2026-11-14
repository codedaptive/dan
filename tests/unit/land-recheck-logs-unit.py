#!/opt/homebrew/bin/python3 -u
"""keep_recheck_logs writes a failing step's log under recheck-logs/ and keeps only the newest RECHECK_LOGS_KEPT
logs there."""
import importlib.machinery
import importlib.util
import os
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ["CODETEAM_QUEUE_DIR"] = str(Path(tempfile.mkdtemp(prefix="land-queue-")) / "queue")

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_recheck_logs_unit", str(ROOT / "bin" / "codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)
cl.v54_unmoved = Mock(return_value=False)


def test_only_the_newest_logs_are_kept():
    with tempfile.TemporaryDirectory() as tmp:
        team = SimpleNamespace(dir=Path(tmp))
        folder = Path(tmp) / "recheck-logs"
        folder.mkdir()
        for i in range(cl.RECHECK_LOGS_KEPT + 2):
            old = folder / f"old{i:03d}.log"
            old.write_text("x")
            os.utime(old, (1000 + i, 1000 + i))
        cl.keep_recheck_logs(team, "f" * 40, [{"name": "t", "outcome": "FAIL", "seconds": 1, "tail": [], "text": "x"}])
        names = {p.name for p in folder.iterdir()}
        assert len(names) == cl.RECHECK_LOGS_KEPT and "ffffffffff-t.log" in names
        assert "old000.log" not in names and "old001.log" not in names and "old002.log" not in names


if __name__ == "__main__":
    test_only_the_newest_logs_are_kept()
    print("all passed")
