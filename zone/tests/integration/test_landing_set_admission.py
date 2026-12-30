import json

import pytest

from dan.landing.approval.storage import save_approval
from dan.landing.folders.setup import ensure_ccwuji_repo
from dan.landing.land_files import SETS_FILE
from dan.landing.landing import batch
from dan.landing.shared.records import save_record
from test_landing_backout_record import _batch, _git


@pytest.mark.parametrize("missing,expected", [
    pytest.param(None, ["B", "C", "A"], id="set-at-last-approval"),
    pytest.param("A", ["B"], id="first-member-unapproved"),
    pytest.param("C", ["B"], id="last-member-unapproved"),
])
def test_queue_set_at_last_approval(tmp_path, monkeypatch, missing, expected):
    ports, team, repo, _, record_file, _ = _batch(tmp_path, monkeypatch, 0)
    record_file.unlink()
    base = _git(repo, "rev-parse", "main")
    save_record(ports, team.dir / SETS_FILE, {"pair": {"named": "2026-12-29T00:00:00+00:00", "members": [
        {"zone": "C", "wo": "wo-C"}, {"zone": "A", "wo": "wo-A"},
    ]}})
    ids = {name: letter * 32 for name, letter in zip("ABC", "nml")}
    for number, name in enumerate("ABC", 1):
        _git(repo, "checkout", "-q", "-b", f"source-{name}", "main")
        (repo / name).write_text(f"change {name}")
        _git(repo, "add", name)
        _git(repo, "commit", "-q", "-m", f"request\n\nWuji-Request: rwt-wo-{name}")
        source = _git(repo, "rev-parse", "HEAD")
        tree = _git(repo, "rev-parse", "HEAD^{tree}")
        team.save_wo({"wo": f"wo-{name}", "zone": name})
        commit = _git(repo, "commit-tree", tree, "-p", base, "-m",
                      f"squash {name}\n\nWuji-Change-Id: {ids[name]}\n"
                      f"Wuji-Zone: {name}\nWuji-Squash-Of: {source}")
        _git(repo, "update-ref", f"refs/wuji/squash/{name}", commit)
        if name != missing:
            save_approval(ports, team, name, commit, "review", None)
            approval = team.dir / "approvals" / f"{commit}.json"
            record = json.loads(approval.read_text())
            record["approved"] = f"2026-12-29T00:00:0{number}+00:00"
            approval.write_text(json.dumps(record))
    _git(repo, "checkout", "-q", "main")
    ensure_ccwuji_repo(ports, team)

    assert list(batch.batch_queue(ports, team)) == [ids[name] for name in expected]
