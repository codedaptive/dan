"""lane_work: in a v5 team, a ledger row whose stage starts with blocked, waits, waiting or held is waiting, not work.

Orc-Moot #3978, 2026-11-12: moot-agent-skills' one row, 'plugin-docs-raw-scan · blocked-guard', waits for Bob's walls
decision; its untouched tree made it a DEAD LEAD, and so IDLE WITH WORK, every patrol round. In v5 nothing clears such
a wait by itself (there is no push-up await); what ends it reaches the lane as mail and the lane stages the row again.
A v1 team keeps the await rule (tests/run.sh): a stage word alone silences nothing there.
"""

import importlib.machinery
import importlib.util
import os
import sys
import time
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
        for name in list(os.environ):
            if name.startswith("CT_"):
                os.environ.pop(name)
        loader = importlib.machinery.SourceFileLoader("codeteam_lane_work", str(ROOT / "bin" / "codeteam"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = dont_write_bytecode
        os.environ.clear()
        os.environ.update(environment)


def judge(codeteam, monkeypatch, tmp_path, rows, *, v5):
    """lane_work over these ledger rows, each with one lead tree untouched for two hours and nobody inside it."""
    (tmp_path / ".ledger.md").write_text("".join(f"{n} · {s} · agent-x\n" for n, s in rows))
    now = time.time()
    monkeypatch.setattr(codeteam, "lane_ledger_dir", lambda t, n, r: tmp_path)
    monkeypatch.setattr(codeteam, "awaited", lambda t, n: set())
    monkeypatch.setattr(codeteam, "_lead_paths", lambda t, n, ids: [tmp_path / "tree"])
    monkeypatch.setattr(codeteam, "_last_activity", lambda p: now - 2 * 3600)
    monkeypatch.setattr(codeteam, "_someone_inside", lambda p: False)
    t = SimpleNamespace(m={"land": {"enabled": True}} if v5 else {})
    _, active, dead, parked, queued = codeteam.lane_work(t, "lane", {}, now)
    return active, dead, parked, queued


@pytest.mark.parametrize("stage", ["blocked-guard", "blocked", "waits-promote", "waiting-Bob-scope",
                                   "held-until-first-promote", "Blocked: walls"])
def test_v5_waiting_row_is_not_work(codeteam, monkeypatch, tmp_path, stage):
    assert judge(codeteam, monkeypatch, tmp_path, [("r", stage)], v5=True) == ([], [], 0, [])


@pytest.mark.parametrize("stage", ["lead-started", "review", "reported-Fable-held-Q-54", "blockedx", "unblocked"])
def test_v5_other_rows_are_still_judged_by_their_tree(codeteam, monkeypatch, tmp_path, stage):
    assert judge(codeteam, monkeypatch, tmp_path, [("r", stage)], v5=True) == ([], ["r"], 0, [])


def test_v1_keeps_the_await_rule(codeteam, monkeypatch, tmp_path):
    assert judge(codeteam, monkeypatch, tmp_path, [("r", "blocked-guard")], v5=False) == ([], ["r"], 0, [])


def test_v5_queued_rows_still_count(codeteam, monkeypatch, tmp_path):
    rows = [("b", "blocked-guard"), ("q", "queued")]
    assert judge(codeteam, monkeypatch, tmp_path, rows, v5=True) == ([], [], 0, ["q"])
