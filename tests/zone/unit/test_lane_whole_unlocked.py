# codechi:test zit
"""Whole-run unlocking from recorded filtered or narrower passes."""
import json

import pytest
from dan.zone.lane_whole_unlocked import lane_whole_unlocked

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
def repo(tmp_path, zone_ports):
    zone_ports.files.ensure_folder(tmp_path / "pk/A")
    zone_ports.files.write_atomic(tmp_path / "pk/A/test_a.py", "test")
    return tmp_path


@pytest.mark.parametrize("pass_key, result, time, key, directory, tail, failing_files, delete, bad, expected, extra", [(*row, {}) for row in [
    ("one pk/A -k x", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, True),
    ("one pk/A/test_a.py", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, True),
    ("one ./pk/A/test_a.py", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, True),
    ("one {root}/pk/A/test_a.py", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, True),
    ("one pk/A/test_a.py", "PASS", LATER, "one pk/A", "pk/A", "FAIL {root}/pk/A/test_a.py (exit 1)", [], False, False, True),
    ("one pk/A/test_other.py", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, False),
    ("one pk", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, True),
    ("one .", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, True),
    ("one ./pk/", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, True),
    ("one pk -k x", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, False),
    (None, "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], True, False, True),
    ("one pk/A -k x group=integration", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, False),
    ("one pk/A -k x group=integration", "PASS", LATER, "one pk/A group=integration", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, True),
    ("one pk/A -k x", "PASS", EARLIER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, False),
    ("one pk/A -k x", "FAIL", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, False),
    (None, "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, False),
    (None, "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, True, False),
    ("one pk/A/test_a.py", "PASS", LATER, "one .", ".", "FAIL {root}/pk/A/test_a.py (exit 1)", [], False, False, True),
    ("one pk/A -k x", "PASS", FAIL_TIME, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, False),
    (None, "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/deleted.py (exit 1)", ["pk/A/test_a.py"], False, False, False),
]] + [
    ("one pk/A -k x", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, False, {"skipped": 1}),
    ("one pk/A -k x", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, True, {"skipped": 0}),
    ("one pk/A -k x", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, False, {"tail": ["= 3 passed, 1 skipped in 0.2s ="]}),
    ("one pk/A -k x", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, True, {"tail": ["= 3 passed in 0.2s ="]}),
], ids=["filtered", "narrow", "dot-narrow", "absolute-narrow", "absolute-tail", "other-file", "wider", "root", "dot-wider",
        "filtered-wider", "deleted", "other-group", "same-group", "earlier", "later-fail", "no-pass", "bad-record",
        "root-absolute-tail", "same-time", "existing-recorded", "skipped", "clean", "legacy-skipped", "legacy-clean"])
def test_lane_whole_unlocked(zone_ports, repo, pass_key, result, time, key, directory, tail, failing_files, delete, bad, expected, extra):
    if pass_key is not None:
        zone_ports.files.write_atomic(repo / ".test-record-p.json", json.dumps({"key": pass_key.format(root=repo), "result": result, "time": time} | extra))
    if delete:
        zone_ports.files.remove(repo / "pk/A/test_a.py")
    if bad:
        zone_ports.files.write_atomic(repo / ".test-record-bad.json", "{not json")
    rec = {"key": "one ." if directory == "." else "one pk/A", "result": "FAIL", "time": FAIL_TIME, "tail": [tail.format(root=repo)]}
    if failing_files:
        rec["failing_files"] = failing_files
    assert lane_whole_unlocked(repo, key, directory, rec, key_parts, key_groups, ports=zone_ports) is expected
