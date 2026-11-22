"""Puts the repo's share/ on sys.path once, for the pytest files here and in the folders below, and gives the shared
lane's tests one by-path loader of a share/ file (the fixture load_share).

No autouse fixture and no hook: this folder also holds other lanes' tests. The shell tests here and the hyphenated
scripts run without pytest and never load this file.
"""
import importlib.util
from pathlib import Path
import sys

import pytest

SHARE = Path(__file__).resolve().parents[2] / "share"
if str(SHARE) not in sys.path:
    sys.path.insert(0, str(SHARE))


@pytest.fixture
def load_share():
    """Return load(file, host=None): a fresh copy of share/<file>, not registered in sys.modules, with `host` set
    before it runs, so a piece can be tested alone against a stand-in for the facade it reads its names from."""
    def load(file, host=None):
        spec = importlib.util.spec_from_file_location(f"zone_tests_{Path(file).stem}", SHARE / file)
        module = importlib.util.module_from_spec(spec)
        if host is not None:
            module.host = host
        spec.loader.exec_module(module)
        return module
    return load
