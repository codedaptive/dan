"""The guard uses the ownership module in the same copied package, even with a different checkout loaded."""
import importlib
from pathlib import Path
import shutil
import sys


def test_import_finds_checkout_walls(tmp_path, monkeypatch):
    source = Path(__file__).resolve().parents[3] / "lib/dan"
    for name in ("__init__.py", "hooks/__init__.py", "hooks/zone_guard/__init__.py",
                 "hooks/zone_guard/orc_package_refusal.py", "hooks/zone_guard/code_package_folder.py",
                 "model/__init__.py", "model/errors.py", "paths/__init__.py", "paths/walls.py", "paths/patterns.py"):
        target = tmp_path / "dan" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)
    with (tmp_path / "dan/paths/walls.py").open("a") as stream:
        stream.write('\nMARK = "temp-share-walls"\n')
    monkeypatch.syspath_prepend(str(tmp_path))
    # Restore the entire Dan namespace, including imports made while loading the copy.
    original = {name: module for name, module in sys.modules.items() if name == "dan" or name.startswith("dan.")}
    for name in original:
        del sys.modules[name]
    try:
        guard = importlib.import_module("dan.hooks.zone_guard.orc_package_refusal")
        assert guard.lane_walls.MARK == "temp-share-walls"
        assert Path(guard.lane_walls.__file__) == tmp_path / "dan/paths/walls.py"
    finally:
        for name in tuple(sys.modules):
            if name == "dan" or name.startswith("dan."):
                del sys.modules[name]
        sys.modules.update(original)
