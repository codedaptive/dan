import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock


ROOT = Path(__file__).resolve().parents[2]


def test_land_module_loads_once_and_caches(monkeypatch):
    spec = importlib.util.spec_from_file_location("land_module_test", ROOT / "bin/land_v55/session/land_module.py")
    module = importlib.util.module_from_spec(spec)
    module.host = SimpleNamespace(TOOL_DIR=Path("/tools"))
    spec.loader.exec_module(module)

    loaded = object()
    loader = SimpleNamespace(exec_module=Mock())
    source_loader = Mock(return_value=loader)
    land_spec = SimpleNamespace(loader=loader)
    spec_from_loader = Mock(return_value=land_spec)
    module_from_spec = Mock(return_value=loaded)
    monkeypatch.setattr(module, "SourceFileLoader", source_loader)
    monkeypatch.setattr(module, "importlib", SimpleNamespace(util=SimpleNamespace(
        spec_from_loader=spec_from_loader, module_from_spec=module_from_spec)))

    assert module.land_module() is loaded
    assert module.land_module() is loaded
    source_loader.assert_called_once_with("codeteam_land", "/tools/bin/codeteam-land")
    spec_from_loader.assert_called_once_with("codeteam_land", loader)
    module_from_spec.assert_called_once_with(land_spec)
    loader.exec_module.assert_called_once_with(loaded)
