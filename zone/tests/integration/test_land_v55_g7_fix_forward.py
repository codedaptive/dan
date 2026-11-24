"""G7 fix-forward findings through the real landing commands."""
import importlib
import json
import os
from pathlib import Path

import pytest

setup = importlib.import_module("land-v55-setup")
ROOT = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)
_batch = setup.load_entry("fix_forward_batch_fixture", ROOT / "zone/tests/integration/test_land_v55_batch.py", run=None)
batch = _batch.batch
invoke = _batch.invoke


@pytest.mark.parametrize("failure, recipient, zone, where", [
    ("lib/test_lib.py:2 boom", "Coord-lib", "lib", "lib/test_lib.py:2"),
    ("G7 check failed: linker error", "Orc-Codeteam-jj", "orc", "G7"),
], ids=["placed", "placeless"])
def test_single_squash_off_path_failure_publishes(batch, failure, recipient, zone, where):
    cl, team, box, manifest, changes = batch
    for change in changes[1:]:
        (team.dir / "approvals" / f"{change.change_id}.json").unlink()
    assert invoke(cl, manifest, "land-change") == 0
    record = json.loads((team.dir / "v55-landing.json").read_text())
    assert "batch" not in record
    team.notify.reset_mock()
    assert invoke(cl, manifest, "land-verdict", "fail", "--failure", failure) == 0
    fid = f"{changes[0].change_id}#1"
    requests = [call.args for call in team.notify.call_args_list
                if call.args[1] == "REQUEST" and (call.args[0].startswith("Coord-") or call.args[0] == "Orc-Codeteam-jj")]
    assert len(requests) == 1 and requests[0][0] == recipient
    assert requests[0][2].startswith(f"FIX-FORWARD {fid} |")
    assert f"finding-drop {fid}" in requests[0][2] and f"--fixes {fid}" in requests[0][2]
    findings = json.loads((team.dir / "findings" / f"{changes[0].change_id}.json").read_text())
    assert len(findings) == 1
    assert {key: findings[0][key] for key in ("id", "state", "zone", "where", "by", "what")} == {
        "id": fid, "state": "open", "zone": zone, "where": where, "by": "G7", "what": failure}
    rows = [json.loads(line) for line in (team.dir / "v55-published.jsonl").read_text().splitlines()]
    assert [row["change_id"] for row in rows] == [changes[0].change_id]
    assert box.git("show", "main:app/value.py") == "VALUE = 'app landed'"


def test_unowned_failure_deduplicates_open_finding(batch):
    cl, team, box, manifest, changes = batch
    assert invoke(cl, manifest, "land-change") == 0
    record = json.loads((team.dir / "v55-landing.json").read_text())
    folder = team.root / cl.INTEGRATION_FOLDER
    team.notify.reset_mock()
    assert invoke(cl, manifest, "land-verdict", "fail", "--failure", "lib/test_lib.py:2 boom") == 0
    assert cl.unowned_failure(team, folder, record, "lib/test_lib.py:2 boom again") == []
    requests = [call.args for call in team.notify.call_args_list
                if call.args[1] == "REQUEST" and call.args[0] == "Coord-lib"]
    assert len(requests) == 1
    fid = f"{changes[0].change_id}#1"
    assert requests[0][2].startswith(f"FIX-FORWARD {fid} |")
    findings = json.loads((team.dir / "findings" / f"{changes[0].change_id}.json").read_text())
    assert [(item["id"], item["state"]) for item in findings] == [(fid, "open")]


def test_unowned_failure_finding_drop_withdraws_message(batch, monkeypatch):
    import shlex
    import subprocess

    cl, team, box, manifest, changes = batch
    assert invoke(cl, manifest, "land-change") == 0
    team.notify = type(team).notify.__get__(team)
    team.cfg["notify"] = "printf '2026-11-23 06:28 | #42 | codeteam | REQUEST lane -> lane | %s\\n' {text}"
    team.cfg["withdraw"] = "echo withdraw {manifest} {ids} --note {note}"
    commands = []
    popen = subprocess.Popen

    def synchronous_popen(args, *pos, **kwargs):
        process = popen(args, *pos, **kwargs)
        if kwargs.get("start_new_session"):
            commands.append(args)
            assert process.wait() == 0
        return process

    monkeypatch.setattr(subprocess, "Popen", synchronous_popen)
    assert invoke(cl, manifest, "land-verdict", "fail", "--failure", "lib/test_lib.py:2 boom") == 0
    fid = f"{changes[0].change_id}#1"
    log = team.dir / "fix-forward-sent.log"
    assert log.exists()
    sent = log.read_text().splitlines()
    assert len(sent) == 1 and "| #42 |" in sent[0] and f"FIX-FORWARD {fid} |" in sent[0]
    assert invoke(cl, manifest, "finding-drop", fid, "--reason", "x") == 0
    withdrawals = [shlex.split(cmd) for cmd in commands if cmd.startswith("echo withdraw ")]
    assert len(withdrawals) == 1 and withdrawals[0][:4] == ["echo", "withdraw", str(manifest), "42"]


@pytest.mark.parametrize("placed, returned", [
    (["app/value.py:1 app error", "web/value.py:1 web error", "api/value.py:1 api error"], True),
    ([], False),
], ids=["all-members-return", "no-members-return"])
def test_placeless_failure_is_filed_at_batch_verdict(batch, placed, returned):
    cl, team, box, manifest, changes = batch
    assert invoke(cl, manifest, "land-change") == 0
    record = json.loads((team.dir / "v55-landing.json").read_text())
    assert [member["change_id"] for member in record["batch"]] == [change.change_id for change in changes]
    assert not (team.root / cl.INTEGRATION_FOLDER / ".codegraph").exists()
    main_before = box.commit_id("main")
    team.notify.reset_mock()
    placeless = "G7 check failed: linker error"
    failures = [arg for failure in [*placed, placeless] for arg in ("--failure", failure)]

    assert invoke(cl, manifest, "land-verdict", "fail", *failures) == 0
    requests = [call.args for call in team.notify.call_args_list if call.args[1] == "REQUEST"]
    for change, zone in zip(changes, ("app", "web", "api")):
        zone_requests = [request for request in requests if request[0] == f"Coord-{zone}"]
        assert len(zone_requests) == (1 if returned else 0)
        if returned:
            assert change.change_id in zone_requests[0][2]
            assert f"{zone}/value.py:1" in zone_requests[0][2]
    fid = f"{changes[0].change_id}#1"
    orc_requests = [request for request in requests if request[0] == "Orc-Codeteam-jj"]
    assert len(orc_requests) == 1
    assert orc_requests[0][2].startswith(f"FIX-FORWARD {fid} |")
    findings = json.loads((team.dir / "findings" / f"{changes[0].change_id}.json").read_text())
    assert len(findings) == 1
    assert {key: findings[0][key] for key in ("id", "state", "by", "zone", "where", "kind", "severity", "what")} == {
        "id": fid, "state": "open", "by": "G7", "zone": "orc", "where": "G7", "kind": "test",
        "severity": 2, "what": placeless,
    }
    if returned:
        assert box.commit_id("main") == main_before
    else:
        published = [json.loads(line) for line in (team.dir / "v55-published.jsonl").read_text().splitlines()]
        assert [row["change_id"] for row in published] == [change.change_id for change in changes]
    assert not (team.dir / "v55-landing.json").exists()
