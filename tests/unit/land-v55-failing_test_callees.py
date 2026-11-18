"""Callees of the function enclosing the failing test."""
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_test_callees", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict("os.environ", {"SSH_AUTH_SOCK": "/tmp/test-agent.sock"}), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def run_callees(monkeypatch):
    monkeypatch.setattr(cl, "function_ranges", Mock(return_value=[("first", 1, 9), ("test_it", 10, 30)]), raising=False)
    run = Mock()
    monkeypatch.setattr(cl.subprocess, "run", run)
    return run


def test_reads_callee_definitions_for_enclosing_symbol(run_callees, tmp_path):
    run_callees.return_value = SimpleNamespace(returncode=0, stderr="", stdout='{"definitions":[{"callees":[{"filePath":"app/a.py","startLine":12},{"filePath":"lib/b.py","startLine":30}]}]}')
    assert cl.failing_test_callees(SimpleNamespace(), tmp_path, "tests/test.py", 17) == [("app/a.py", 12), ("lib/b.py", 30)]
    assert "test_it" in run_callees.call_args.args[0]


@pytest.mark.parametrize("output", ["not json", '{"definitions": {}}', '{"definitions": [{"callees": [{"filePath": "a.py"}]}]}'])
def test_bad_json_or_shape_returns_none(run_callees, tmp_path, output):
    run_callees.return_value = SimpleNamespace(returncode=0, stderr="", stdout=output)
    assert cl.failing_test_callees(SimpleNamespace(), tmp_path, "tests/test.py", 17) is None


@pytest.mark.parametrize("error", [OSError("missing"), subprocess.TimeoutExpired("codegraph", 1)])
def test_command_failure_returns_none(run_callees, tmp_path, error):
    run_callees.side_effect = error
    assert cl.failing_test_callees(SimpleNamespace(), tmp_path, "tests/test.py", 17) is None


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
