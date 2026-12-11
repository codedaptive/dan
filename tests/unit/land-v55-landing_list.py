"""G7 changed paths and blast dependents."""
import importlib
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_landing_list")


@pytest.mark.parametrize("index, installed, answer, header", [
    pytest.param(None, False, None, "no ccting or CodeGraph index in {folder}: changed files listed instead", id="no-index"),
    pytest.param("tessera", False, None, "ccting not installed: changed files listed instead", id="missing-ccting"),
    pytest.param("codegraph", False, None, "codegraph not installed: changed files listed instead", id="missing-codegraph"),
    pytest.param("tessera", True, "bad", "ccting blast gave no usable answer in {folder}: changed files listed instead", id="ccting-invalid"),
    pytest.param("tessera", True, '{"completeness":{"complete":false,"reasons":[{"kind":"incomplete-index","detail":"the index\'s last build or sync did not finish"}]},"indexState":[]}', "ccting blast gave no usable answer in {folder}: changed files listed instead", id="ccting-partial"),
    pytest.param("codegraph", True, "bad", "codegraph blast gave no usable answer in {folder}: changed files listed instead", id="codegraph-invalid"),
    pytest.param("tessera", True, "success", "changed functions and their callers (ccting blast):", id="ccting-success"),
    pytest.param("codegraph", True, "success", "changed functions and their callers (codegraph blast):", id="codegraph-success"),
])
def test_landing_list(monkeypatch, tmp_path, capsys, index, installed, answer, header):
    team = SimpleNamespace(repo=tmp_path, c=Mock(return_value=["**/tests/*.py"]))
    monkeypatch.setattr(cl, "out", Mock(return_value="app/a.py\nweb/tests/test_view.py\n"))
    if index:
        (tmp_path / ".codegraph").mkdir()
        (tmp_path / ".codegraph" / f"{index}.db").touch()
    if answer == "success":
        # A dependent test file is left out, and a dependent named twice is listed once.
        answer = json.dumps({"seeds": [{"name": "changed", "path": "app/a.py", "span": "L1-L2"}],
                             "impacted": [{"name": "caller", "path": "app/b.py", "span": "L3-L4"},
                                          {"name": "view", "path": "app/tests/test_b.py", "span": "L5-L6"},
                                          {"name": "again", "path": "app/b.py", "span": "L7-L8"}]})
    monkeypatch.setattr(cl.subprocess, "run", Mock(return_value=SimpleNamespace(stdout=answer, returncode=0)))
    monkeypatch.setattr(cl.shutil, "which", lambda name: name if installed else None)
    expected = ["app/a.py", "web/tests/test_view.py"]
    lines = [header.format(folder=tmp_path)]
    if answer and answer.startswith('{"seeds"'):
        expected.append("app/b.py")
        lines += ["  changed (app/a.py:L1-L2)", "    called by caller (app/b.py:3)",
                  "    called by view (app/tests/test_b.py:5)", "    called by again (app/b.py:7)"]
    else:
        lines += ["  app/a.py", "  web/tests/test_view.py"]
    assert cl.landing_list(team, tmp_path, "base", "merge") == expected
    assert capsys.readouterr().out.splitlines() == lines
