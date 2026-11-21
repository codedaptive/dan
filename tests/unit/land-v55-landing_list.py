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


@pytest.mark.parametrize("globs, changed, blast, expected, output, check_test", [
    pytest.param(["**/tests/*.py"], "app/tests/test_changed.py\napp/a.py\n",
                 (["  caller"], ["web/tests/test_view.py", "app/a.py", "app/b.py", "app/b.py"]),
                 ["app/tests/test_changed.py", "app/a.py", "app/b.py"],
                 "changed functions and their callers (codegraph blast):\n  caller\n", True, id="blast"),
    pytest.param([], "app/a.py\nweb/tests/test_view.py\n", None,
                 ["app/a.py", "web/tests/test_view.py"],
                 "no CodeGraph index in {folder}: changed files listed instead\n  app/a.py\n  web/tests/test_view.py\n", False, id="no-index"),
])
def test_landing_list(monkeypatch, tmp_path, capsys, globs, changed, blast, expected, output, check_test):
    team = SimpleNamespace(repo=tmp_path, c=Mock(return_value=globs))
    monkeypatch.setattr(cl, "out", Mock(return_value=changed))
    monkeypatch.setattr(cl, "landing_blast", Mock(return_value=blast))
    is_test = Mock(side_effect=lambda path, globs: path in {"web/tests/test_view.py", "app/tests/test_changed.py"})
    monkeypatch.setattr(cl, "is_test_file", is_test)
    assert cl.landing_list(team, tmp_path, "base", "merge") == expected
    assert capsys.readouterr().out == output.format(folder=tmp_path)
    if check_test:
        is_test.assert_any_call("web/tests/test_view.py", ["**/tests/*.py"])


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
