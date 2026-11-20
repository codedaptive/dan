import importlib.machinery
import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def codeteam():
    environment = os.environ.copy()
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        if "herdr" in os.environ.get("SSH_AUTH_SOCK", ""):
            os.environ.pop("SSH_AUTH_SOCK")
        for name in list(os.environ):
            if name.startswith("CT_"):
                os.environ.pop(name)
        loader = importlib.machinery.SourceFileLoader("codeteam_refresh_cwds", str(ROOT / "bin" / "codeteam"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = dont_write_bytecode
        os.environ.clear()
        os.environ.update(environment)


def test_refresh_live_cwds_reloads_the_cached_process_listing(codeteam, monkeypatch):
    calls = []

    def fake_run(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            return SimpleNamespace(stdout="p123\nn/nonexistent-root-xyz/first/subdir\n")
        return SimpleNamespace(stdout="p456\nn/nonexistent-root-xyz/second/subdir\n")

    monkeypatch.setattr(codeteam, "subprocess", SimpleNamespace(run=fake_run))
    monkeypatch.setattr(codeteam, "_CWDS", None)

    assert codeteam._someone_inside(Path("/nonexistent-root-xyz/first")) is True
    assert codeteam._someone_inside(Path("/nonexistent-root-xyz/second")) is False
    assert len(calls) == 1

    assert codeteam.refresh_live_cwds() is None
    assert codeteam._CWDS is None
    assert len(calls) == 1
    assert codeteam._someone_inside(Path("/nonexistent-root-xyz/first")) is False
    assert codeteam._someone_inside(Path("/nonexistent-root-xyz/second")) is True
    assert len(calls) == 2
