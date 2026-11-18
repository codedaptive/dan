"""Zone ZITs for slow-test reporting through real landing, jj and Git.

The disposable team's test command prints a fake zone-tool timing; no long test runs.
"""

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


def _configure(box, seconds, outcome):
    capture = box.root / "notifications"
    output = f"zone-tool: queued 4 s, ran {seconds} s (job fake-1)\nzone-test: {outcome} (fake)\n"
    command = f"printf %s {shlex.quote(output)}"
    if outcome == "FAIL":
        command += "; exit 1"
    notify = "printf '%s|%s|%s\\n' {kind} {to} {text} >> " + shlex.quote(str(capture))
    manifest = box.manifest.read_text().replace('notify = "true"', f"notify = {json.dumps(notify)}", 1)
    box.manifest.write_text(manifest + f"test = {json.dumps(command)}\n")
    box.cut("slow-zit")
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
        "steps side by side counted once; R-26 limit 15); slowest: tests app (app) 16.0 min; "
        "follow-up slow#1 opened for zone app; a flag, not a hold.",
    ])


def test_over_limit_passing_zit_flags_and_notifies_without_holding(sandbox, monkeypatch):
    box = sandbox
    capture = _configure(box, 960, "PASS")
    commit = box.commit_id("@-", cwd=box.team / "zwt/app")
    recorded = _record_spawns(monkeypatch)
    result = box.land("zit", "app")
    assert "zit app: PASS" in result.stdout
    assert len([cmd for cmd in recorded if str(capture) in cmd]) == 2
    _assert_flag_and_notifications(box, capture, commit)


def test_at_limit_zit_passes_without_flag_or_notifications(sandbox, monkeypatch):
    box = sandbox
    capture = _configure(box, 900, "PASS")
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


def test_over_limit_failing_zit_still_flags_and_notifies(sandbox, monkeypatch):
    box = sandbox
    capture = _configure(box, 960, "FAIL")
    commit = box.commit_id("@-", cwd=box.team / "zwt/app")
    recorded = _record_spawns(monkeypatch)
    result = box.land("zit", "app", expected=3)
    assert "zit app: FAIL" in result.stdout
    assert len([cmd for cmd in recorded if str(capture) in cmd]) == 2
    _assert_flag_and_notifications(box, capture, commit)
