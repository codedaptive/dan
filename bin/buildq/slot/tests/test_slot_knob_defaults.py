import importlib.machinery
import importlib.util
import json
from pathlib import Path

import pytest


@pytest.mark.parametrize("value, expected", [(None, 4), ("", 4), ("  ", 4), ("3", 3)])
def test_jobs(monkeypatch, value, expected):
    monkeypatch.delenv("CODETEAM_JOBS_PER_SLOT", raising=False)
    if value is not None:
        monkeypatch.setenv("CODETEAM_JOBS_PER_SLOT", value)
    loader = importlib.machinery.SourceFileLoader(
        "codeteam_slot", str(Path(__file__).resolve().parents[3] / "codeteam-slot")
    )
    slot = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(slot)
    assert type(slot.JOBS) is int
    assert slot.JOBS == expected


@pytest.mark.parametrize("name", ["CODETEAM_BUILDQ_TICK", "CODETEAM_BUILDQ_STALE"])
@pytest.mark.parametrize("value", ["", "  "])
def test_wait_in_queue(monkeypatch, tmp_path, name, value):
    for knob in ("CODETEAM_JOBS_PER_SLOT", "CODETEAM_BUILDQ_TICK", "CODETEAM_BUILDQ_STALE"):
        monkeypatch.delenv(knob, raising=False)
    monkeypatch.setenv(name, value)
    loader = importlib.machinery.SourceFileLoader(
        "codeteam_slot", str(Path(__file__).resolve().parents[3] / "codeteam-slot")
    )
    slot = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(slot)
    job = tmp_path / "job.json"
    job.write_text(json.dumps({"state": "running"}))
    assert slot.wait_in_queue(tmp_path, job, 0) is None
