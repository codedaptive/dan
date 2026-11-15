"""The pure touches_zone case of the v5.5 seat contract, run against bin/codeteam-land loaded directly."""
import importlib.machinery
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_seat_touches", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader("cl_seat_touches", loader)
cl = importlib.util.module_from_spec(spec)
with patch("subprocess.run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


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
