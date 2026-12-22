# codechi:test zit
import json
from types import SimpleNamespace

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.land_files import LANDING_FILE, POSITIONS_FILE
from dan.landing.publication.batch import _publish_members
from dan.paths.landing import PUBLISHED_FILE
from dan.testing.landing_folders import folder_case


@pytest.mark.parametrize("jin", [0, 2], ids=["jin0-make-result", "jin2-no-result"])
def test_batch_publishes_g7_evidence(jin):
    ports = folder_case()
    team = RequestTeam(ports)
    team.m = {"land": {"jin": jin}}
    team.zones = {"app": ["app"], "web": ["web"]}
    team.zone_moves_after_lock = []
    ports.error = print
    ports.commit_header = lambda folder, rev: (["base"], ["subject", "Wuji-Squash-Of: source"])
    ports.history_git = lambda args, folder: SimpleNamespace(
        stdout="base\nsubject\nWuji-Squash-Of: source\n" if "-1" in args else ""
    )
    ports.docs_queue = lambda: SimpleNamespace(append_docs_job=lambda *args: None)
    team.save_record(team.dir / POSITIONS_FILE, {"refs": {"refs/heads/main": "tip"}})
    members = [
        {"zone": "app", "commit": "s1", "change_id": "A", "position": "p1", "changed": []},
        {"zone": "web", "commit": "s2", "change_id": "B", "position": "p2", "changed": []},
    ]
    rec = {"batch": members, "base": "tip", "time": "now"}
    if jin == 0:
        rec["g7_result"] = {
            "steps": [{"step": "app", "outcome": "PASS", "records": [".test-record-0271a3d94d89.json"]}],
            "passed": 1, "failed": 0,
        }
    else:
        rec.update(g7_tested="tip", result_ids=["proof"])
    team.save_record(team.dir / LANDING_FILE, rec)
    _publish_members(ports, team, members, rec, team.repo, "land-verdict", "tip")
    rows = [json.loads(line) for line in ports.files.read_text(team.dir / PUBLISHED_FILE).splitlines()]
    assert [row["change_id"] for row in rows] == ["A", "B"]
    for row in rows:
        if jin == 0:
            assert row["g7_result"] == {
                "steps": [{"step": "app", "outcome": "PASS", "records": [".test-record-0271a3d94d89.json"]}],
                "passed": 1, "failed": 0,
            }
        else:
            assert "g7_result" not in row
            assert row["result_ids"] == ["proof"]
