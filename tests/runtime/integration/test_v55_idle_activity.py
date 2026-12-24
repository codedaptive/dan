# codechi:test zit
import json

import pytest


@pytest.mark.parametrize("sender,expected", [
    pytest.param("codeteam", 200, id="from-codeteam-skipped"),
    pytest.param("ccdan", 200, id="from-ccdan-skipped"),
    pytest.param("Orc-T", 300, id="from-other-counts"),
])
def test_last_activity(runtime_session, shared_files, tmp_path, sender, expected):
    manifest = tmp_path / "team.toml"
    shared_files.write_text(manifest, f'product = "t"\nrepo = "{tmp_path}/repo"\nbase = "main"\n'
                                      f'worktree_root = "{tmp_path}/team-root"\n')
    team = runtime_session.Team(manifest)
    record = team.inbox("runtime") / "read" / "message.json"
    shared_files.ensure_folder(record.parent)
    shared_files.write_text(record, json.dumps({"from": sender}))
    shared_files.set_times_ns(record, 300_000_000_000, 300_000_000_000)
    assert runtime_session.last_activity(team, "runtime", {"launched_at": 100, "activity_floor": 200}) == expected
