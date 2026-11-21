"""Setup shared by zone-tool's tests: the repo root, the path-loaded bin/zone-tool, and patching its globals."""
import importlib.machinery
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "share"), str(ROOT / "zone")]


@pytest.fixture(scope="session")
def root():
    return ROOT


@pytest.fixture(scope="session")
def zt():
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        loader = importlib.machinery.SourceFileLoader(f"zone_tool_entry_{Path(__file__).parent.name}",
                                                      str(ROOT / "bin" / "zone-tool"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = previous


@pytest.fixture
def patch_zt(zt, monkeypatch):
    """patch_zt(name, value, modules=None): set `name` on the given modules, or, with none given, on the entry and
    on every zone_tool.* module that holds it (each module binds its own copy of an imported name)."""
    def patch(name, value, modules=None):
        if modules is None:
            monkeypatch.setattr(zt, name, value, raising=False)
            modules = [module for key, module in list(sys.modules.items())
                       if key.startswith("zone_tool.") and hasattr(module, name)]
        for module in modules:
            monkeypatch.setattr(module, name, value)
    return patch
