"""Zone ZITs for slow-test reporting through real landing, jj and Git.

The disposable team's test command writes a fake zone-test record and prints a fake zone-tool timing and the zone-test
summary line naming the record; no long test runs.
"""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import runpy
import shlex
import time

import pytest


ROOT = Path(__file__).resolve().parents[3]
_fixtures = runpy.run_path(str(ROOT / "tests/integration/test_land_v55_real.py"))
sandbox = _fixtures["sandbox"]
repository_seed = _fixtures["repository_seed"]
pytestmark = _fixtures["pytestmark"]
cl = _fixtures["cl"]


def _record_spawns(monkeypatch):
    recorded = []
    original = cl.spawn

    def recorder(cmd, env=None):
        recorded.append(cmd)
        return original(cmd, env=env)

    monkeypatch.setattr(cl, "spawn", recorder)
    return recorded


def _configure(box, ran, record_seconds, outcome, *, build_seconds=None, write_record=True, old_record=False):
    capture = box.root / "notifications"
    record = box.team / "zwt/app/.test-record-fake.json"
    assert not record.exists()
    data = {
        "key": "fake", "result": outcome, "seconds": record_seconds,
        "counts": ["1 passed" if outcome == "PASS" else "1 failed"], "log": "fake-test.log",
    }
    if build_seconds is not None:
        data["build_seconds"] = build_seconds
    script = '''import datetime, json, pathlib, sys
record, ran, outcome, data, write_record = sys.argv[1:]
exit_code = 0 if outcome == "PASS" else 1
if write_record == "true":
    data = json.loads(data)
    data["time"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    pathlib.Path(record).write_text(json.dumps(data))
print(f"zone-tool: queued 4 s, ran {ran} s (job fake-1)")
print(f"zone-test: {outcome} (exit {exit_code}); record {record}")
sys.exit(exit_code)
'''
    command = shlex.join(["python3", "-c", script, str(record), str(ran), outcome, json.dumps(data),
                          str(write_record and not old_record).lower()])
    notify = "printf '%s|%s|%s\\n' {kind} {to} {text} >> " + shlex.quote(str(capture))
    manifest = box.manifest.read_text().replace('notify = "true"', f"notify = {json.dumps(notify)}", 1)
    box.manifest.write_text(manifest + f"test = {json.dumps(command)}\n")
    box.cut("slow-zit")
    if old_record:
        data["time"] = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        record.write_text(json.dumps(data))
    return capture


def _notifications(capture, count):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        lines = capture.read_text().splitlines() if capture.exists() else []
        if len(lines) >= count:
            return lines
        time.sleep(0.05)
    return capture.read_text().splitlines() if capture.exists() else []


def _assert_flag_and_notifications(box, capture, commit):
    assert (box.land_dir / "landed.log").exists()
    rows = [json.loads(line) for line in (box.land_dir / "landed.log").read_text().splitlines()]
    rows = [row for row in rows if row.get("zit") == "zone/app"]
    assert len(rows) == 1
    assert rows[0]["commit"] == commit
    assert rows[0]["slow_tests"] == {
        "total_s": 960, "limit_s": 900,
        "steps": [{"step": "tests app (app)", "run_s": 960, "queued_s": 4}],
    }
    assert (box.land_dir / "slow-tests.json").exists()
    entries = json.loads((box.land_dir / "slow-tests.json").read_text())
    assert len(entries) == 1
    entry = entries[0]
    assert entry["id"] == "slow#1"
    assert entry["zone"] == "app"
    assert entry["from"] == {"wo": "zone/app", "stage": "G4", "commit": commit}
    assert entry["total_s"] == 960
    assert entry["steps"] == [{"step": "tests app (app)", "run_s": 960, "queued_s": 4}]
    assert entry["state"] == "open"
    assert entry["closed"] is None
    assert entry["closed_by"] is None
    assert sorted(_notifications(capture, 2)) == sorted([
        "REQUEST|Coord-app|SLOW TESTS FOLLOW-UP slow#1 | zone app | ran in zone/app at G4, "
        f"commit {commit[:10]} | tests ran 16.0 min of run time (R-35 limit 15) | slowest: "
        "tests app (app) 16.0 min. Route it as a work order: find why these tests take that long "
        "and write it up in a report; the team's designer reviews it and takes it to Bob if it needs a "
        f"rule change. Land it in the zone's next squash, codeteam-land {box.manifest} squash app "
        "--fixes slow#1, whose publish closes the follow-up. Nothing is held.",
        "NOTE|orc|SLOW TESTS zit zone/app: G4 tests ran 16.0 min of run time (waits excluded, "
        "steps side by side counted once; R-35 limit 15); slowest: tests app (app) 16.0 min; "
        "follow-up slow#1 opened for zone app; a flag, not a hold.",
    ])


@pytest.mark.parametrize("outcome, exit_code, write_record", [
    ("PASS", 0, True), ("FAIL", 3, True), ("PASS", 0, False),
], ids=["passing", "failing", "missing-record"])
def test_over_limit_zit_flags_and_notifies(sandbox, monkeypatch, outcome, exit_code, write_record):
    box = sandbox
    capture = _configure(box, 960, 960, outcome, write_record=write_record)
    commit = box.commit_id("@-", cwd=box.team / "zwt/app")
    recorded = _record_spawns(monkeypatch)
    result = box.land("zit", "app", expected=exit_code)
    if not write_record:
        assert not (box.team / "zwt/app/.test-record-fake.json").exists()
    assert f"zit app: {outcome}" in result.stdout
    assert len([cmd for cmd in recorded if str(capture) in cmd]) == 2
    _assert_flag_and_notifications(box, capture, commit)


@pytest.mark.parametrize("ran, record_seconds, build_seconds, old_record", [
    (900, 900, None, False), (960, 600, None, False),
    (960, 960, 360, False), (600, 960, None, True),
], ids=["at-limit", "record-under-limit", "record-build", "old-record"])
def test_not_over_limit_zit_passes_without_flag_or_notifications(
    sandbox, monkeypatch, ran, record_seconds, build_seconds, old_record,
):
    box = sandbox
    capture = _configure(box, ran, record_seconds, "PASS", build_seconds=build_seconds, old_record=old_record)
    recorded = _record_spawns(monkeypatch)
    result = box.land("zit", "app")
    assert "zit app: PASS" in result.stdout
    log = box.land_dir / "landed.log"
    rows = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    assert not [row for row in rows if "slow_tests" in row]
    assert not (box.land_dir / "slow-tests.json").exists()
    # notify spawns a detached child nothing waits for, so an empty capture file cannot prove
    # absence; the spawn call itself happens inside land, before box.land returns.
    assert not [cmd for cmd in recorded if str(capture) in cmd]
