"""Zone ZIT for squash --fixes slow follow-ups with real jj and Git."""

import json
from pathlib import Path
from runpy import run_path


ROOT = Path(__file__).resolve().parents[3]
_REAL = run_path(str(ROOT / "tests/integration/test_land_v55_real.py"))
sandbox, repository_seed, pytestmark = (
    _REAL["sandbox"], _REAL["repository_seed"], _REAL["pytestmark"]
)


def _ready(box):
    tree = box.cut("feature")
    (tree / "app/a.txt").write_text("slow follow-up fix\n")
    box.jj("commit", "-m", "feature", cwd=tree)
    box.land("join", "feature")
    box.land("folder-remove", "feature")


def _followup(box, *, closed=False):
    entry = {
        "id": "slow#1",
        "zone": "app",
        "opened": "2026-11-15T00:00:00Z",
        "from": {"wo": "zone/app", "stage": "G4", "commit": box.seed},
        "total_s": 960.0,
        "steps": [{"name": "zone-test", "seconds": 960.0}],
        "state": "closed" if closed else "open",
        "closed": "2026-11-15T01:00:00Z" if closed else None,
        "closed_by": "prior-change" if closed else None,
    }
    path = box.land_dir / "slow-tests.json"
    path.write_text(json.dumps([entry]) + "\n")
    return path


def _refused_without_moving(box, fid, message):
    zone = box.team / "zwt/app"
    before = (box.commit_id("zone/app"), box.commit_id("@-", cwd=zone),
              box.commit_id("@", cwd=zone))
    path = box.land_dir / "slow-tests.json"
    original = path.read_bytes() if path.exists() else None
    record = box.repo / ".jj/codeteam-squash-zone%2Fapp"
    fixes = box.land_dir / "v55-fixes.json"
    assert not record.exists()
    assert not fixes.exists()
    result = box.land("squash", "app", "--fixes", fid, expected=1)
    assert result.stderr == message
    assert result.stdout == ""
    assert (box.commit_id("zone/app"), box.commit_id("@-", cwd=zone),
            box.commit_id("@", cwd=zone)) == before
    assert not record.exists()
    assert not fixes.exists()
    if original is None:
        assert not path.exists()
    else:
        assert path.read_bytes() == original


def test_open_slow_followup_is_recorded_without_closing(sandbox):
    box = sandbox
    _ready(box)
    path = _followup(box)
    original = path.read_bytes()
    result = box.land("squash", "app", "--fixes", "slow#1")
    verb, change, commit = result.stdout.split()
    assert result.stdout == f"squash {change} {commit}\n"
    assert verb == "squash"
    assert result.stderr == ""
    assert box.commit_id(change) == commit
    assert box.commit_id("zone/app") == commit
    assert json.loads((box.land_dir / "v55-fixes.json").read_text()) == {change: ["slow#1"]}
    assert path.read_bytes() == original
    assert json.loads(path.read_text())[0]["state"] == "open"


def test_missing_slow_followup_is_refused_without_moving(sandbox):
    box = sandbox
    _ready(box)
    _followup(box)
    _refused_without_moving(
        box, "slow#2",
        f"squash app --fixes slow#2: no open slow-tests follow-up slow#2 ({box.land_dir / 'slow-tests.json'})\n",
    )


def test_closed_slow_followup_is_refused_without_moving(sandbox):
    box = sandbox
    _ready(box)
    _followup(box, closed=True)
    _refused_without_moving(
        box, "slow#1",
        f"squash app --fixes slow#1: no open slow-tests follow-up slow#1 ({box.land_dir / 'slow-tests.json'})\n",
    )


def test_missing_slow_tests_file_is_refused_without_moving(sandbox):
    box = sandbox
    _ready(box)
    _refused_without_moving(
        box, "slow#1",
        f"squash app --fixes slow#1: no open slow-tests follow-up slow#1 ({box.land_dir / 'slow-tests.json'})\n",
    )
