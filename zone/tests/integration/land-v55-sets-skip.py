"""A set with a refused member waits while an unrelated squash lands, in real jj."""
import importlib
import json
import sys

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
_helpers = sets_setup.helpers
repository_seed = sets_setup.repository_seed
pytestmark = sets_setup.pytestmark
prepared = importlib.import_module("land-v55-sets-squashed").skip_prepared


def test_land_change_skips_refused_set_and_lands_unrelated_member(prepared, monkeypatch):
    box, changes = prepared
    box.jj("new", changes["app"][0], "-m", "unfolded fix")
    (box.repo / "app/a.txt").write_text("app work\nfix not yet folded\n")
    fix = box.commit_id("@")
    with monkeypatch.context() as clock:
        for second, zone in enumerate(("lib", "app", "web")):
            clock.setattr(_helpers.cl, "now", lambda: f"2026-01-01T00:00:0{second}+00:00")
            options = ["--with-fix", fix] if zone == "app" else []
            box.land("approve", *changes[zone], *options)
    messages = []
    notify = _helpers.cl.Team.notify

    def record_notify(team, to, kind, text):
        messages.append((to, kind, text))
        return notify(team, to, kind, text)

    monkeypatch.setattr(_helpers.cl.Team, "notify", record_notify)
    result = box.land("land-change", "--all")
    assert "skipped set S" in result.stdout
    landed_lib = f'landed {changes["lib"][0]}'
    off_lib = f'off integration: {changes["lib"][0]} comes off with set S; it waits for the next batch'
    landed_web = f'landed {changes["web"][0]}'
    assert landed_lib in result.stdout
    assert off_lib in result.stdout
    assert landed_web in result.stdout
    assert result.stdout.index(landed_lib) < result.stdout.index(off_lib) < result.stdout.index(landed_web)
    for zone in ("lib", "app"):
        box.run(["git", "merge-base", "--is-ancestor", changes[zone][1], "integration"], expected=1)
    box.run(["git", "merge-base", "--is-ancestor", changes["web"][1], "integration"])
    for zone in ("lib", "app"):
        assert not any(changes[zone][0] in text or f"zone/{zone}" in text or to == zone
                       for to, _, text in messages)
    record = json.loads((box.land_dir / "v55-landing.json").read_text())
    assert record["change_id"] == changes["web"][0]


def test_land_change_waits_for_set_member_withdrawn_after_queue(prepared, monkeypatch):
    box, changes = prepared
    with monkeypatch.context() as clock:
        for second, zone in enumerate(("lib", "app", "web")):
            clock.setattr(_helpers.cl, "now", lambda: f"2026-01-01T00:00:0{second}+00:00")
            box.land("approve", *changes[zone])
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
    for zone in ("lib", "app"):
        box.run(["git", "merge-base", "--is-ancestor", changes[zone][1], "integration"], expected=1)
    box.run(["git", "merge-base", "--is-ancestor", changes["web"][1], "integration"])


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
