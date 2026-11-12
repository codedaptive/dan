"""The pure touches_zone case of the v5.5 seat contract. Its harness (`cl`) is the integration file's, loaded here."""
import importlib.machinery
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("land_v55_seat_integration", str(ROOT / "tests" / "integration" / "land-v55-seat.py"))
spec = importlib.util.spec_from_loader(loader.name, loader)
seat = importlib.util.module_from_spec(spec)
loader.exec_module(seat)
cl = seat.cl


def test_touches_zone_globs_and_directories():
    zones = {"app": ["extras/*.txt", "src"]}
    assert cl.touches_zone(zones, ["extras/a.txt"], "app") is True
    assert cl.touches_zone(zones, ["extras/a.md"], "app") is False
    assert cl.touches_zone(zones, ["other/a.txt"], "app") is False
    assert cl.touches_zone(zones, ["EXTRAS/a.txt"], "app") is False
    assert cl.touches_zone(zones, ["src/a.txt"], "app") is True
    assert cl.touches_zone(zones, ["src-other/a.txt"], "app") is False
    assert cl.touches_zone(zones, ["extras/sub/a.txt"], "app") is True


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
