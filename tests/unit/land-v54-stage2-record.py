#!/opt/homebrew/bin/python3 -u
"""stage2_record turns step results into the Stage 2 record's rows with the contract's fields and rounding, pure."""
import importlib.machinery
import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ["CODETEAM_QUEUE_DIR"] = "/nonexistent/land-queue"

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v54_stage2_record", str(ROOT / "bin" / "codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_stage2_record_has_contract_fields_and_rounding():
    assert cl.stage2_record([{"name": "compile A", "outcome": "PASS", "seconds": 1.24, "tail": ["noise"]},
                             {"name": "tests A", "outcome": "HUNG", "seconds": 2.36, "tail": []}]) == [
        {"step": "compile A", "result": "pass", "seconds": 1.2},
        {"step": "tests A", "result": "hung", "seconds": 2.4}]


if __name__ == "__main__":
    test_stage2_record_has_contract_fields_and_rounding()
    print("all passed")
