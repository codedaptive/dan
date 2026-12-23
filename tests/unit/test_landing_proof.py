# codechi:test zit
import json
from pathlib import Path

import pytest
from dan.fakes.ccjin import Check, FakeJin
from dan.landing.checks import proof
from landing_cases import PROOF_0, PROOF_3, PROOF_3_OBJECT, PROOF_4_OBJECT, PROOF_5, ScriptedJin
from landing_cases import case  # noqa: F401


@pytest.mark.parametrize(
    "script, expected_exit, expected_calls, expected_message",
    [
        ([PROOF_5, PROOF_0], 0, 2, None),
        ([PROOF_5, PROOF_5], 5, 2, "Work remains in /request"),
        ([PROOF_3], 3, 1, "Jin refused: unable to run tests"),
        ([PROOF_3_OBJECT], 3, 1, "Jin refused: unable to run tests (files: a.py)"),
    ],
    ids=["5-then-0", "5-then-5", "3", "3-object"],
)
def test_gate_repeats_exit_5(case, capsys, script, expected_exit, expected_calls, expected_message):
    ports, team = case
    ports.jin = ScriptedJin(ports.clock, script)
    result = proof.gate(ports, team, Path("/request"), level="zut", base="base")
    assert result["exit"] == expected_exit
    assert len(ports.jin.calls) == expected_calls
    assert [call[:4] for call in ports.jin.calls] == [
        ("prove", Path("/request"), "zut", "base")
    ] * expected_calls
    stderr = capsys.readouterr().err
    assert (expected_message in stderr) if expected_message else "Work remains" not in stderr
    assert "{" not in stderr


def test_gate_exit_4_notifies_creator_with_readable_refusal(case):
    ports, team = case
    ports.jin = ScriptedJin(ports.clock, [PROOF_4_OBJECT])
    with pytest.raises(SystemExit):
        proof.gate(ports, team, Path("/request"), level="zut", base="base")
    (message,) = [text for recipient, kind, text in team.notifications if (recipient, kind) == ("creator", "NOTE")]
    assert "unable to run tests (files: a.py)" in message
    assert "{" not in message


def test_slow_zone_keeps_only_store_references(case):
    ports, team = case

    def slow(inputs):
        ports.clock.sleep(901)
        return True

    ports.jin = FakeJin(ports.clock, {"tests::slow": Check((), slow)})
    assert not proof.gate(ports, team, team.repo, level="zit", timing=("G4", "commit", "app"))["exit"]
    (entry,) = json.loads(ports.files.read_text(team.dir / "slow-tests.json"))
    assert entry["zone"] == "app" and entry["result_ids"] == ["0000000000000001"]
    assert "total_s" not in entry and entry["steps"] == [{"step": "tests::slow"}]
    row = json.loads(ports.files.read_text(team.dir / "landed.log"))
    assert set(row) == {"time", "stage", "commit", "result_ids"}
    assert team.notifications[0][0] == "Coordinator-app"


def test_historical_proof_removes_worktree(case):
    ports, team = case
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.working(repo).files["src"] = b"ok"
    git.stage(repo)
    commit = git.commit(repo, "candidate")
    assert proof.prove_commit(ports, team, commit)["exit"] == 0
    ((_, tree, level, base, _, _),) = ports.jin.calls
    assert (level, base) == ("rit", commit + "^")
    assert str(tree) not in git.repositories and not ports.files.exists(tree.parent)
