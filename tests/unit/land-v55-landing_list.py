"""G7 changed paths and blast dependents."""
import importlib.machinery
import importlib.util
import subprocess
import sys

import pytest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

loader = importlib.machinery.SourceFileLoader("cl_landing_list", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_blast_excludes_dependent_tests_but_keeps_changed_tests(monkeypatch, tmp_path, capsys):
    team = SimpleNamespace(repo=tmp_path, c=Mock(return_value=["**/tests/*.py"]))
    monkeypatch.setattr(cl, "out", Mock(return_value="app/tests/test_changed.py\napp/a.py\n"))
    monkeypatch.setattr(cl, "landing_blast", Mock(return_value=(["  caller"], ["web/tests/test_view.py", "app/a.py", "app/b.py", "app/b.py"])))
    is_test = Mock(side_effect=lambda path, globs: path in {"web/tests/test_view.py", "app/tests/test_changed.py"})
    monkeypatch.setattr(cl, "is_test_file", is_test)
    assert cl.landing_list(team, tmp_path, "base", "merge") == ["app/tests/test_changed.py", "app/a.py", "app/b.py"]
    assert capsys.readouterr().out == "changed functions and their callers (codegraph blast):\n  caller\n"
    is_test.assert_any_call("web/tests/test_view.py", ["**/tests/*.py"])


def test_no_index_returns_changed_files(monkeypatch, tmp_path, capsys):
    team = SimpleNamespace(repo=tmp_path, c=Mock(return_value=[]))
    monkeypatch.setattr(cl, "out", Mock(return_value="app/a.py\nweb/tests/test_view.py\n"))
    monkeypatch.setattr(cl, "landing_blast", Mock(return_value=None))
    monkeypatch.setattr(cl, "is_test_file", Mock())
    assert cl.landing_list(team, tmp_path, "base", "merge") == ["app/a.py", "web/tests/test_view.py"]
    assert capsys.readouterr().out == f"no CodeGraph index in {tmp_path}: changed files listed instead\n  app/a.py\n  web/tests/test_view.py\n"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
