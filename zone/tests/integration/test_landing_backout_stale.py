# codechi:test zit
import json
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

from dan.testing.landing_folders import landing_case  # noqa: F401
from dan.landing.approval.records import approval_record
from dan.landing.approval.storage import save_approval
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE, POSITIONS_FILE
from dan.landing.landing.backout import cmd_back_out
from dan.testing.g7_marker import g7_marker

OLD_BASE, NEW_BASE = "a" * 40, "b" * 40


@pytest.mark.parametrize(
    "g7,recorded_base,result_ids,resets,g7_alive_after,denied",
    [
        pytest.param("live", NEW_BASE, ["r1"], [OLD_BASE, NEW_BASE], False, False, id="stale-stops-live-g7"),
        pytest.param("live", OLD_BASE, ["r1"], [], True, False, id="current-refused"),
        pytest.param("live", OLD_BASE, [], [OLD_BASE], False, False, id="untested-stops-live-g7"),
        pytest.param("dead", OLD_BASE, ["r1"], [OLD_BASE], False, False, id="dead-pid-does-not-block"),
        pytest.param("live", NEW_BASE, ["r1"], [], True, True, id="stale-g7-survives-stop"),
    ],
)
def test_back_out_started_batch(landing_case, g7, recorded_base, result_ids, resets, g7_alive_after, denied):
    ports, team = landing_case
    team.m = {"base": "develop", "land": {"seed_index": False}}
    folder = team.root / INTEGRATION_FOLDER
    ports.files.ensure_folder(folder)
    ports.files.ensure_folder(team.repo / ".git")
    team.save_record(team.dir / "ccwuji-setup.json", {})
    path = team.dir / LANDING_FILE
    positions = team.dir / POSITIONS_FILE
    marker = g7_marker(ports, g7)
    pid = marker.get("g7_pid")
    if denied:
        ports.proc.denied.add(pid)

    def ccwuji_back_out(folder, branch, origin):
        assert pid is None or not ports.proc.pid_alive(pid)
        lands_on = OLD_BASE if ports.files.exists(path) else origin
        assert origin == lands_on
        return lands_on

    ports.history.reset_integration = Mock(side_effect=ccwuji_back_out)
    members = [
        {"zone": "alpha", "change_id": "A", "commit": "c" * 40},
        {"zone": "beta", "change_id": "B", "commit": "d" * 40},
    ]
    rec = {"batch": members, "base": OLD_BASE, **marker}
    if result_ids is not None:
        rec["result_ids"] = result_ids
    team.save_record(path, rec)
    team.save_record(positions, {"refs": {"refs/heads/develop": recorded_base, "refs/heads/integration": "batch"}})
    for member in members:
        save_approval(ports, team, member["zone"], member["commit"], "review", None)

    with nullcontext() if resets else pytest.raises(SystemExit) as refusal:
        cmd_back_out(ports, team, SimpleNamespace(hold=[], because=[]))

    assert all(approval_record(ports, team, m["zone"], m["commit"]) is not None for m in members)
    assert ports.history.reset_integration.call_args_list == [call(folder, team.integration, o) for o in resets]
    assert pid is None or ports.proc.pid_alive(pid) is g7_alive_after
    integration = json.loads(ports.files.read_text(positions))["refs"]["refs/heads/integration"]
    if resets:
        assert not ports.files.exists(path)
        assert integration == resets[-1]
    else:
        assert refusal.value.code == 5
        assert json.loads(ports.files.read_text(path)) == rec
        assert json.loads(ports.files.read_text(positions)) == {
            "refs": {"refs/heads/develop": recorded_base, "refs/heads/integration": "batch"}
        }
