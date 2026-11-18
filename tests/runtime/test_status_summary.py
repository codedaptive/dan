import importlib.machinery
import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]

COUNTS = {("main", "integration"): "3", ("integration", "exchange"): "2"}
TEAM = SimpleNamespace(product="p", base="main", integration="integration", exchange="exchange")


@pytest.fixture(scope="module")
def codeteam():
    environment = os.environ.copy()
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        if "herdr" in os.environ.get("SSH_AUTH_SOCK", ""):
            os.environ.pop("SSH_AUTH_SOCK")
        for name in ("CT_COMPACT_HOURS", "CT_EXIT_HOURS", "CT_SWAP_IDLE_MIN", "CT_API_RESUME_PER_RUN"):
            os.environ.pop(name, None)
        loader = importlib.machinery.SourceFileLoader("codeteam", str(ROOT / "bin" / "codeteam"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = dont_write_bytecode
        os.environ.clear()
        os.environ.update(environment)


def ahead(lo, hi):
    return COUNTS[(lo, hi)]


def test_v55_gives_integration_against_base_only(codeteam, monkeypatch):
    monkeypatch.setattr(codeteam, "land_v55", lambda t: True)
    assert codeteam.status_summary(TEAM, ahead) == "p: integration is 3 ahead of main"


def test_off_v55_adds_exchange_against_integration(codeteam, monkeypatch):
    monkeypatch.setattr(codeteam, "land_v55", lambda t: False)
    assert codeteam.status_summary(TEAM, ahead) == \
        "p: integration is 3 ahead of main; exchange is 2 ahead of integration"
