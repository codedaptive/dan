"""Zone ZIT: a real jj and Git publish closes and reports a slow-tests follow-up."""

import json
from pathlib import Path
from runpy import run_path
import shlex
import time
import tomllib


ROOT = Path(__file__).resolve().parents[3]
_REAL = run_path(str(ROOT / "tests" / "integration" / "test_land_v55_real.py"))
sandbox, repository_seed, pytestmark = (
    _REAL["sandbox"], _REAL["repository_seed"], _REAL["pytestmark"]
)


def test_publish_closes_named_slow_followup_and_notifies_designer(sandbox):
    box = sandbox
    capture = box.root / "notices"
    notify = f"printf '%s|%s|%s\\n' {{kind}} {{to}} {{text}} >> {shlex.quote(str(capture))}"
    manifest = box.manifest.read_text().replace(
        "[land]\n", '[[assistants]]\nname = "Designer-App"\nrole = "designer"\n[land]\n', 1
    ).replace('notify = "true"', f"notify = {json.dumps(notify)}", 1)
    tomllib.loads(manifest)
    box.manifest.write_text(manifest)

    tree = Path(box.land("wo-cut", "app", "slow-report").stdout.strip())
    (tree / "app/a.txt").write_text("slow tests report\n")
    box.jj("commit", "-m", "slow report", cwd=tree)
    box.land("join", "slow-report")
    box.land("zit", "app")
    followup = {
        "id": "slow#1", "zone": "app", "opened": "2026-11-01T00:00:00Z",
        "from": {"wo": "zone/app", "stage": "G4", "commit": "original-commit"},
        "total_s": 960.0,
        "steps": [{"step": "tests app (app)", "run_s": 960.0, "queued_s": 0.0}],
        "state": "open", "closed": None, "closed_by": None,
    }
    other = {
        "id": "slow#2", "zone": "lib", "opened": "2026-11-02T00:00:00Z",
        "from": {"wo": "zone/lib", "stage": "G4", "commit": "other-commit"},
        "total_s": 970.0,
        "steps": [{"step": "tests lib (lib)", "run_s": 970.0, "queued_s": 0.0}],
        "state": "open", "closed": None, "closed_by": None,
    }
    slow_file = box.land_dir / "slow-tests.json"
    slow_file.write_text(json.dumps([followup, other]))
    verb, change, commit = box.land(
        "squash", "app", "-m", "slow report", "--fixes", "slow#1"
    ).stdout.split()
    assert verb == "squash"
    box.land("approve", change, commit)
    box.land("land-change", change)
    result = box.land("land-verdict", change, "pass")

    closed, untouched = json.loads(slow_file.read_text())
    assert isinstance(closed["closed"], str) and closed["closed"]
    assert closed == {**followup, "state": "closed", "closed": closed["closed"], "closed_by": change}
    assert untouched == other
    assert f"closed slow#1 (fixed by {change})" in result.stdout.splitlines()
    assert change not in json.loads((box.land_dir / "v55-fixes.json").read_text())

    expected = (f"NOTE|Designer-App|slow#1's report landed in {change}: "
                "review it and take it to Bob if it needs a rule change")
    deadline = time.monotonic() + 30
    lines = []
    while time.monotonic() < deadline:
        lines = capture.read_text().splitlines() if capture.exists() else []
        if expected in lines:
            break
        time.sleep(0.05)
    assert [line for line in lines if line.startswith("NOTE|Designer-App|")] == [expected]
    assert not any("slow#2's report landed" in line for line in lines)
