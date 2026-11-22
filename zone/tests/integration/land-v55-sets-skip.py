"""A skipped set waits whole while unrelated squashes land, in real jj."""
import fcntl
import importlib
import json
import sys

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
_helpers = sets_setup.helpers
repository_seed = sets_setup.repository_seed
pytestmark = sets_setup.pytestmark
prepared = importlib.import_module("land-v55-sets-squashed").skip_prepared


def test_land_change_waits_for_locked_set_and_lands_it_next(prepared, monkeypatch):
    box, changes = prepared
    messages = []
    notify = _helpers.cl.Team.notify

    def record_notify(team, to, kind, text):
        messages.append((to, kind, text))
        return notify(team, to, kind, text)

    monkeypatch.setattr(_helpers.cl.Team, "notify", record_notify)
    before = box.git("rev-parse", "integration").stdout.strip()
    lock = box.repo / ".jj/codeteam-zit-zone%2Fapp.lock"
    with lock.open("a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        result = box.land("land-change", "--all")
        fcntl.flock(handle, fcntl.LOCK_UN)
    assert "skipped set S: it waits whole for the next batch" in result.stdout
    assert box.git("rev-parse", "integration^1").stdout.strip() == before
    assert box.git("rev-parse", "integration^2").stdout.strip() == changes["web"][1]
    for zone in ("lib", "app"):
        box.run(["git", "merge-base", "--is-ancestor", changes[zone][1], "integration"], expected=1)
        assert not any(changes[zone][0] in text or f"zone/{zone}" in text or to == zone
                       for to, _, text in messages)
    box.land("land-verdict", "pass")
    before_set = box.git("rev-parse", "integration").stdout.strip()
    box.land("land-change", "--all")
    members = json.loads((box.land_dir / "v55-landing.json").read_text())["batch"]
    assert [member["change_id"] for member in members] == [changes["lib"][0], changes["app"][0]]
    assert box.git("rev-parse", f'{members[0]["position"]}^1').stdout.strip() == before_set
    assert box.git("rev-parse", f'{members[1]["position"]}^1').stdout.strip() == members[0]["position"]
    assert box.git("rev-parse", "integration").stdout.strip() == members[1]["position"]


def test_land_change_waits_for_set_member_withdrawn_after_queue(prepared, monkeypatch):
    box, changes = prepared
    before = box.git("rev-parse", "integration").stdout.strip()
    batch_queue = _helpers.cl.batch_queue

    def queue_then_withdraw(team, cfg):
        queued = batch_queue(team, cfg)
        _helpers.cl.jj_withdraw(
            box.repo, box.team / "zwt/lib", "main", "zone/lib", config=cfg,
            keep=lambda commit: box.git("update-ref", f'refs/archive/squash/{changes["lib"][0]}', commit),
        )
        return queued

    monkeypatch.setattr(_helpers.cl, "batch_queue", queue_then_withdraw)
    box.land("land-change", "--all")
    assert box.git("rev-parse", "integration^1").stdout.strip() == before
    assert box.git("rev-parse", "integration^2").stdout.strip() == changes["web"][1]
    for zone in ("lib", "app"):
        box.run(["git", "merge-base", "--is-ancestor", changes[zone][1], "integration"], expected=1)
    record = json.loads((box.land_dir / "v55-landing.json").read_text())
    assert [member["change_id"] for member in record.get("batch", [record])] == [changes["web"][0]]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
