# codechi:test zit
import json
from pathlib import Path

import pytest
from dan.landing.checks import proof
from dan.landing.folders import zit
from dan.landing.shared.commands import GATE
from landing_cases import PROOF_3, PROOF_5, ScriptedJin
from landing_cases import case  # noqa: F401


@pytest.mark.parametrize(
    "script, expected_code, expected_calls",
    [([PROOF_3], GATE, 1), ([PROOF_5, PROOF_5], 1, 2)],
    ids=["3", "5-then-5"],
)
def test_request_gate_saves_failed_proof(case, script, expected_code, expected_calls):
    ports, team = case
    ports.jin = ScriptedJin(ports.clock, script)
    rec = {"tree": "/request", "wo": "R"}
    with pytest.raises(SystemExit) as stop:
        proof.request_gate(ports, team, rec, "base")
    assert stop.value.code == expected_code
    assert len(ports.jin.calls) == expected_calls
    assert team.wo("R") == {"tree": "/request", "wo": "R", "result_ids": []}


def test_request_uses_locked_zone_tip_without_groups(case):
    ports, team = case
    rec = {"tree": "/request", "wo": "R"}
    proof.request_gate(ports, team, rec, "zone-sha")
    ((verb, folder, level, base, within, env),) = ports.jin.calls
    assert (verb, folder, level, base) == ("prove", Path("/request"), "zut", "zone-sha")
    assert "GROUP" not in env and "CODETEAM_TEST_GROUP" not in env
    assert rec == {"tree": "/request", "wo": "R", "result_ids": ["0000000000000001"]}


def test_refused_request_stays_in_its_folder(case):
    ports, team = case
    ports.jin.files["src"] = "bad"
    with pytest.raises(SystemExit) as stop:
        proof.request_gate(ports, team, {"tree": "/request", "wo": "R"}, "tip")
    assert stop.value.code == 1 and len(ports.jin.calls) == 1
    assert set(team.wo("R")) == {"wo", "tree", "result_ids"}


def test_g4_never_accepts_fresh_or_writes_receipts(case):
    ports, team = case
    assert zit._gate(ports, team, team.repo, "app", ("commit", ()), {})
    assert [call[:3] for call in ports.jin.calls] == [("prove", team.repo, "zit")]
    row = json.loads(ports.files.read_text(team.dir / "landed.log"))
    assert set(row) == {"time", "zit", "commit", "result_ids", "passed", "exit"}
    assert row["passed"] is True
    assert row["exit"] == 0
