# codechi:test zit
import inspect
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from dan.landing.cases.real_join_case import real_join_case
from dan.model.feature import Feature


@pytest.mark.parametrize("holder_state", ["cut", "withdrawn"], ids=["open-holder", "withdrawn-holder"])
def test_wo_cut_refuses_unlinked_occupied_feature_slot(tmp_path, monkeypatch, request, holder_state):
    binary = os.environ.get("CCWKO_FEATURE_BINARY")
    if not binary:
        pytest.skip("CCWKO_FEATURE_BINARY must name the pinned ccwko binary")
    setup = real_join_case(tmp_path, monkeypatch, request.addfinalizer, feature=True)
    if not all(hasattr(setup.ports, name) for name in ("feature_policy", "promotion_store", "rejection_history")):
        pytest.skip("waiting for real policy, rejection history and canonical store program wiring")
    policy = setup.ports.feature_policy
    if not hasattr(policy, "order") or "attempt_of" not in inspect.signature(policy.cut).parameters:
        pytest.skip("waiting for Shared order readback and attempt-aware cut")
    if not hasattr(Feature, "current_attempt"):
        pytest.skip("waiting for Shared's typed feature attempt chain")
    store = Path(setup.ports.promotion_store)
    assert store.is_relative_to(tmp_path)
    local_bin = tmp_path / "home/.local/bin"
    local_bin.mkdir(parents=True)
    (local_bin / "ccwko").symlink_to(Path(binary).resolve(strict=True))
    root = Path(__file__).resolve().parents[3]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root / "lib")
    env["PATH"] = os.pathsep.join((str(local_bin), env["PATH"]))

    def land(*args):
        return subprocess.run([sys.executable, str(root / "bin/codeteam-land"), str(setup.manifest), *args],
                              cwd=tmp_path, env=env, text=True, capture_output=True)

    def ccwko(*args):
        result = subprocess.run([str(local_bin / "ccwko"), *args, "--store", str(store), "--json"],
                                cwd=tmp_path, env=env, text=True, capture_output=True)
        return result.returncode, json.loads(result.stdout)

    parent = land("wo-cut", "parent", "--goal", "goal", "--done", "done")
    assert parent.returncode == 0, parent.stderr
    for args in (("cut", "parent", "--group", "app", "--goal", "goal", "--done-when", "done"),
                 ("cut", "holder", "--parent", "parent", "--group", "app", "--goal", "goal", "--done-when", "done")):
        code, answer = ccwko(*args, "--at", "2026-12-29T12:00:00Z", "--actor", "test")
        assert code == 0, answer
    if holder_state == "withdrawn":
        code, answer = ccwko("withdraw", "holder", "--reason", "fixture", "--at", "2026-12-29T12:00:00Z",
                             "--actor", "test")
        assert code == 0, answer
    code, before = ccwko("feature", "parent")
    assert code == 0, before
    result = land("wo-cut", "other", "--parent", "parent", "--group", "app", "--goal", "goal", "--done", "done")
    assert result.returncode == 3, result.stderr
    assert "group-taken" in result.stderr
    code, after = ccwko("feature", "parent")
    assert code == 0, after
    assert after == before
