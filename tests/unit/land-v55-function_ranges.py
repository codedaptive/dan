"""CodeGraph symbol maps give inclusive function ranges."""
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_function_ranges", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict("os.environ", {"SSH_AUTH_SOCK": "/tmp/test-agent.sock"}), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_ranges_end_before_next_symbol_and_at_file_end(tmp_path, monkeypatch):
    (tmp_path / "source.py").write_text("line\n" * 12)
    output = "- `alpha` (function) source.py — :2\n- `beta` (function) source.py — :8\n"
    monkeypatch.setattr(cl.subprocess, "run", Mock(return_value=SimpleNamespace(stdout=output, stderr="", returncode=0)))
    assert cl.function_ranges(SimpleNamespace(), tmp_path, "source.py") == [("alpha", 2, 7), ("beta", 8, 12)]


@pytest.mark.parametrize("error", [OSError("missing"), subprocess.TimeoutExpired("codegraph", 1)])
def test_command_failure_returns_none(tmp_path, monkeypatch, error):
    monkeypatch.setattr(cl.subprocess, "run", Mock(side_effect=error))
    assert cl.function_ranges(SimpleNamespace(), tmp_path, "source.py") is None


def test_unreadable_map_returns_none(tmp_path, monkeypatch):
    monkeypatch.setattr(cl.subprocess, "run", Mock(return_value=SimpleNamespace(stdout="not a symbol map", stderr="", returncode=0)))
    assert cl.function_ranges(SimpleNamespace(), tmp_path, "source.py") is None


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
