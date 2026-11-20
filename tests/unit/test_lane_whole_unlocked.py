"""share/lane_whole_unlocked.py alone: when a whole run of a DIR may follow that DIR's whole FAIL. key_parts and
key_groups are fakes reading the "one <DIR> [filters] [group=..]" key form zone-tool's _key_parts/_key_groups read."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))
from lane_whole_unlocked import lane_whole_unlocked

FAIL_TIME = "2026-11-06T10:00:00+00:00"
LATER = "2026-11-06T10:05:00+00:00"
EARLIER = "2026-11-06T09:55:00+00:00"


def key_parts(key):
    w = key.split()
    if len(w) < 2 or w[0] != "one":
        return None, None, []
    return w[0], w[1], [x for x in w[2:] if not x.startswith("group=")]


def key_groups(key):
    return tuple(sorted(w for w in key.split() if w.startswith("group=")))


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "pk/A").mkdir(parents=True)
    (tmp_path / "pk/A/test_a.py").write_text("test")
    return tmp_path


def fail_record(tail=("FAIL pk/A/test_a.py (exit 1)",)):
    return {"key": "one pk/A", "result": "FAIL", "time": FAIL_TIME, "tail": list(tail)}


def write(root, name, key, result="PASS", time=LATER):
    (root / f".test-record-{name}.json").write_text(json.dumps({"key": key, "result": result, "time": time}))


def unlocked(root, key="one pk/A", rec=None):
    return lane_whole_unlocked(root, key, "pk/A", rec or fail_record(), key_parts, key_groups)


def test_filtered_pass_of_dir_unlocks(repo):
    write(repo, "f", "one pk/A -k x")
    assert unlocked(repo) is True


@pytest.mark.parametrize("form", ["pk/A/test_a.py", "./pk/A/test_a.py", "absolute"])
def test_narrower_named_pass_unlocks_in_any_form(repo, form):
    write(repo, "n", "one " + (str(repo / "pk/A/test_a.py") if form == "absolute" else form))
    assert unlocked(repo) is True


def test_absolute_tail_names_relative_narrower_pass(repo):
    write(repo, "n", "one pk/A/test_a.py")
    assert unlocked(repo, rec=fail_record([f"FAIL {repo}/pk/A/test_a.py (exit 1)"])) is True


def test_narrower_pass_not_named_stays_locked(repo):
    write(repo, "n", "one pk/A/test_other.py")
    assert unlocked(repo) is False


@pytest.mark.parametrize("wider", ["pk", ".", "./pk/"])
def test_whole_pass_of_wider_dir_unlocks(repo, wider):
    write(repo, "w", f"one {wider}")
    assert unlocked(repo) is True


def test_filtered_pass_of_wider_dir_stays_locked(repo):
    write(repo, "w", "one pk -k x")
    assert unlocked(repo) is False


def test_deleted_failure_files_unlock(repo):
    (repo / "pk/A/test_a.py").unlink()
    assert unlocked(repo) is True


def test_pass_in_another_group_stays_locked(repo):
    write(repo, "g", "one pk/A -k x group=integration")
    assert unlocked(repo) is False


def test_pass_in_same_group_unlocks(repo):
    write(repo, "g", "one pk/A -k x group=integration")
    assert unlocked(repo, key="one pk/A group=integration") is True


def test_pass_before_the_fail_stays_locked(repo):
    write(repo, "e", "one pk/A -k x", time=EARLIER)
    assert unlocked(repo) is False


def test_later_fail_stays_locked(repo):
    write(repo, "l", "one pk/A -k x", result="FAIL")
    assert unlocked(repo) is False


def test_no_pass_stays_locked(repo):
    assert unlocked(repo) is False


def test_unreadable_record_is_skipped(repo):
    (repo / ".test-record-bad.json").write_text("{not json")
    assert unlocked(repo) is False


def test_root_dir_absolute_tail_relative_file_pass_unlocks(repo):
    write(repo, "n", "one pk/A/test_a.py")
    rec = {"key": "one .", "result": "FAIL", "time": FAIL_TIME,
           "tail": [f"FAIL {repo}/pk/A/test_a.py (exit 1)"]}
    assert lane_whole_unlocked(repo, "one .", ".", rec, key_parts, key_groups) is True


def test_pass_at_fail_time_stays_locked(repo):
    write(repo, "same", "one pk/A -k x", time=FAIL_TIME)
    assert unlocked(repo) is False


def test_existing_recorded_file_keeps_deleted_tail_locked(repo):
    rec = fail_record(["FAIL pk/A/deleted.py (exit 1)"])
    rec["failing_files"] = ["pk/A/test_a.py"]
    assert unlocked(repo, rec=rec) is False
