import importlib.machinery
import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]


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


def team(lab=False):
    """Team.target is the base for a lab, exchange otherwise."""
    return SimpleNamespace(base="main", integration="integration", exchange="exchange", lab=lab,
                           target="main" if lab else "exchange")


@pytest.fixture
def v55(codeteam, monkeypatch):
    monkeypatch.setattr(codeteam, "land_v55", lambda t: True)


@pytest.fixture
def off_v55(codeteam, monkeypatch):
    monkeypatch.setattr(codeteam, "land_v55", lambda t: False)


def test_v55_ref_lane_keeps_its_ref(codeteam, v55):
    assert codeteam.lane_start(team(), {"ref": "feature"}) == "feature"


def test_v55_lane_is_cut_from_integration(codeteam, v55):
    assert codeteam.lane_start(team(), {}) == "integration"


def test_v55_empty_ref_is_cut_from_integration(codeteam, v55):
    assert codeteam.lane_start(team(), {"ref": ""}) == "integration"


def test_v55_lab_lane_is_cut_from_base(codeteam, v55):
    assert codeteam.lane_start(team(lab=True), {}) == "main"


def test_off_v55_lane_is_cut_from_exchange(codeteam, off_v55):
    assert codeteam.lane_start(team(), {}) == "exchange"


def test_off_v55_ref_lane_keeps_its_ref(codeteam, off_v55):
    assert codeteam.lane_start(team(), {"ref": "feature"}) == "feature"
