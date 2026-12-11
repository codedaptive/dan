"""Blast selection and the caller lines returned to G7."""
import importlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_v55_landing_blast_unit")


@pytest.mark.parametrize(
    "indexes,stdout,returncode,tool,result",
    [
        pytest.param({"tessera.db"}, '{"seeds":[{"name":"view","path":"web/view.py","span":"L3-L9"}],"impacted":[{"name":"render","path":"app/a.py","span":"L12-L20"}]}', 0, "ting", ("ccting", (["  view (web/view.py:L3-L9)", "    called by render (app/a.py:12)"], ["app/a.py"])), id="ccting"),
        pytest.param({"tessera.db", "codegraph.db"}, '{"seeds":[{"name":"view","path":"web/view.py","span":"L3-L9"}],"impacted":[{"name":"render","path":"app/a.py","span":"L12-L20"}]}', 0, "ting", ("ccting", (["  view (web/view.py:L3-L9)", "    called by render (app/a.py:12)"], ["app/a.py"])), id="both-prefer-ccting"),
        pytest.param({"codegraph.db"}, '{"seeds":[{"name":"view","path":"web/view.py","span":"L3-L9"}],"impacted":[{"name":"render","path":"app/a.py","span":"L12-L20"}]}', 0, "graph", ("codegraph", (["  view (web/view.py:L3-L9)", "    called by render (app/a.py:12)"], ["app/a.py"])), id="codegraph-only"),
        pytest.param(set(), "", 0, None, ("no ccting or CodeGraph index in /test/folder", None), id="no-index"),
        pytest.param({".codegraph"}, "", 0, None, ("no ccting or CodeGraph index in /test/folder", None), id="bare-directory"),
        pytest.param({"tessera.db"}, '{"completeness":{"indexState":"partial"}}', 0, "ting", ("ccting blast gave no usable answer in /test/folder", None), id="incomplete"),
        pytest.param({"tessera.db"}, '{"completeness":{"indexState":"complete"},"seeds":[{"name":"view","path":"web/view.py","span":"L3-L9"}],"impacted":[{"name":"render","path":"app/a.py","span":"L12-L20"}]}', 0, "ting", ("ccting", (["  view (web/view.py:L3-L9)", "    called by render (app/a.py:12)"], ["app/a.py"])), id="complete-with-completeness"),
        pytest.param({"tessera.db"}, "", 1, "ting", ("ccting blast gave no usable answer in /test/folder", None), id="empty-no-index"),
    ],
)
def test_landing_blast(monkeypatch, indexes, stdout, returncode, tool, result):
    folder = Path("/test/folder")
    monkeypatch.setattr(Path, "exists", lambda path: path.name in indexes or (path.name == ".codegraph" and bool(indexes)))
    monkeypatch.setattr(cl, "CCTING", "ting", raising=False)
    monkeypatch.setattr(cl, "CG", "graph")
    monkeypatch.setattr(cl, "shutil", SimpleNamespace(which=lambda name: f"/bin/{name}"))
    run = Mock(return_value=SimpleNamespace(stdout=stdout, returncode=returncode))
    monkeypatch.setattr(cl, "subprocess", SimpleNamespace(run=run))

    assert cl.landing_blast(None, folder, "base") == result
    if tool is None:
        run.assert_not_called()
    else:
        run.assert_called_once_with([tool, "blast", "-b", "base", "-f", "json", "--strict", "-p", "/test/folder"], capture_output=True, text=True)
