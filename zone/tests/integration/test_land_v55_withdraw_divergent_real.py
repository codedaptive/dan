"""Withdraw a divergent squash in a real jj sandbox."""

import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace

import pytest


pytestmark = [
    pytest.mark.skipif(
        os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
        reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
    ),
    pytest.mark.skipif(not Path("/opt/homebrew/bin/jj").is_file(), reason="jj is not installed"),
]

_spec = importlib.util.spec_from_file_location(
    "codeteam_jj_rework_divergent_helpers",
    Path(__file__).with_name("test_codeteam_jj_rework_divergent_real.py"),
)
_helpers = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_helpers)
sandbox = _helpers.sandbox
squash_state = _helpers.squash_state
jj = _helpers.jj

_withdraw_spec = importlib.util.spec_from_file_location(
    "land_v55.jj_withdraw", Path(__file__).resolve().parents[3] / "bin" / "land_v55" / "jj_withdraw.py",
)
_withdraw = importlib.util.module_from_spec(_withdraw_spec)
_withdraw.host = SimpleNamespace(codeteam_jj=jj)
_withdraw_spec.loader.exec_module(_withdraw)


def test_withdraw_refuses_divergent_squash_without_moving_anything(squash_state):
    box, zone, made = squash_state
    _helpers.publish_other(box)
    moves = jj.move_zones(box.repo, "main", {"zone/test": zone}, config=box.config)
    assert moves["zone/test"].status == "moved"
    box.git("push", "origin", f"{made.commit_id}:refs/heads/zone/test")
    box.jj("git", "fetch")
    before = _helpers.snapshot(box, zone, made.change_id)
    assert len(before[0]) == 2
    record = box.repo / ".jj/codeteam-squash-zone%2Ftest"
    assert record.read_text() == made.change_id + "\n"
    assert box.git("for-each-ref", "refs/archive") == ""
    kept = []

    with pytest.raises(jj.JjError) as caught:
        _withdraw.jj_withdraw(box.repo, zone, "main", "zone/test", config=box.config, keep=kept.append)

    error = caught.value
    assert isinstance(error, jj.Divergent)
    assert error.change_id == made.change_id
    assert error.commits == tuple(before[0])
    assert all(part in str(error) for part in (made.change_id, *before[0], "nothing moved"))
    assert kept == []
    assert _helpers.snapshot(box, zone, made.change_id) == before
    assert record.read_text() == made.change_id + "\n"
    assert box.git("for-each-ref", "refs/archive") == ""
