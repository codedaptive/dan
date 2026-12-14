"""Land must be able to load every loop binding, including optional ones, in a fresh interpreter."""
import ast

import pytest
from child_process import launch  # noqa: F401
from entry_team import ROOT


@pytest.mark.program
def test_land_loop_modules(launch, monkeypatch):  # noqa: F811
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from interface.loop_loads import loop_loads

    land = ROOT / "bin/land_v55"
    loads = {(name, attr) for path in land.rglob("*.py")
             for name, attr in loop_loads(ast.parse(path.read_bytes(), filename=str(path)))}
    assert loads
    loader = land / "session/watch_agent/loop_module.py"
    result = launch("-c", """
import json, runpy, sys
loop_module = runpy.run_path(sys.argv[1])["loop_module"]
for name, attr in json.load(sys.stdin):
    module = loop_module(name)
    if attr is not None:
        getattr(module, attr)
""", loader, event=sorted(loads, key=lambda pair: (pair[0], pair[1] or "")))
    assert result.returncode == 0, result.stderr
