#!/opt/homebrew/bin/python3 -u
"""A Stage 2 test-folder case that makes real directories and a Package.swift in a temp folder for test_folders to
inspect, so it is an integration test. The harness (`cl`) is the unit file's, loaded here by path."""
import importlib.machinery
import importlib.util
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("land_removal_unit", str(ROOT / "tests" / "unit" / "land-removal-units.py"))
spec = importlib.util.spec_from_loader(loader.name, loader)
unit = importlib.util.module_from_spec(spec)
loader.exec_module(unit)
cl = unit.cl


def test_an_owned_folder_with_no_package_is_a_wall_not_a_test_root() -> None:
    # Orc-Moot #3844: moot-mgr owns docs/specs/moot-mgr; its own path is tested, the spec folder is not.
    with tempfile.TemporaryDirectory(prefix="land-owned-") as tmp:
        tree = Path(tmp)
        (tree / "apps" / "moot-mgr").mkdir(parents=True)
        (tree / "docs" / "specs" / "moot-mgr").mkdir(parents=True)
        (tree / "libs" / "SQLCipher").mkdir(parents=True)
        (tree / "libs" / "SQLCipher" / "Package.swift").write_text("")
        team = SimpleNamespace(m={"lanes": [{"name": "moot-mgr", "path": "apps/moot-mgr", "owns": ["docs/specs/moot-mgr",
                                                                                          "libs/SQLCipher"]}]},
                               zones={"moot-mgr": ["apps/moot-mgr", "docs/specs/moot-mgr", "libs/SQLCipher"]},
                               c=lambda key, default: default)
        assert cl.test_folders(team, tree, "moot-mgr", "unit") == ["apps/moot-mgr", "libs/SQLCipher"]


if __name__ == "__main__":
    import inspect
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                print(f"  PASS {name}")
            except Exception as ex:          # report every case, then fail once
                failed += 1
                print(f"  FAIL {name}: {type(ex).__name__}: {ex}")
    print("all passed" if not failed else f"{failed} failed")
    raise SystemExit(1 if failed else 0)
