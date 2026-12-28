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
    return w[0], w[1], [x for x in w[2:] if not x.startswith(("owns=", "group=", "test-group=", "cmd=", "env:"))]


def key_groups(key):
    return tuple(sorted(w for w in key.split() if w.startswith(("group=", "test-group=", "env:"))))


@pytest.fixture
def repo(tmp_path, zone_ports):
    zone_ports.files.ensure_folder(tmp_path / "pk/A")
    zone_ports.files.write_atomic(tmp_path / "pk/A/test_a.py", "test")
    return tmp_path


@pytest.mark.parametrize("pass_key, result, time, key, directory, tail, failing_files, delete, bad, expected, own_makefile", [
    ("one pk/A -k x", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, True, True),
    ("one pk/A/test_a.py", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, True, True),
    ("one ./pk/A/test_a.py", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, True, True),
    ("one {root}/pk/A/test_a.py", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, True, True),
    ("one pk/A/test_a.py", "PASS", LATER, "one pk/A", "pk/A", "FAIL {root}/pk/A/test_a.py (exit 1)", [], False, False, True, True),
    ("one pk/A/test_other.py", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, False, True),
    ("one pk", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, True, True),
    ("one .", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, True, True),
    ("one ./pk/", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, True, True),
    ("one pk -k x", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, False, True),
    (None, "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], True, False, True, True),
    ("one pk/A -k x group=integration", "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, False, True),
    ("one pk/A -k x group=integration", "PASS", LATER, "one pk/A group=integration", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, True, True),
    ("one pk/A -k x", "PASS", EARLIER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, False, True),
    ("one pk/A -k x", "FAIL", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, False, True),
    (None, "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, False, True),
    (None, "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, True, False, True),
    ("one pk/A/test_a.py", "PASS", LATER, "one .", ".", "FAIL {root}/pk/A/test_a.py (exit 1)", [], False, False, True, True),
    ("one pk/A -k x", "PASS", FAIL_TIME, "one pk/A", "pk/A", "FAIL pk/A/test_a.py (exit 1)", [], False, False, False, True),
    (None, "PASS", LATER, "one pk/A", "pk/A", "FAIL pk/A/deleted.py (exit 1)", ["pk/A/test_a.py"], False, False, False, True),
    ("one crates/folders --test folders repeat::", "PASS", LATER, "one crates/folders", "crates/folders",
     "FAIL crates/folders/tests/folders/repeat.rs (exit 1)", [], False, False, True, True),
    ("one crates/folders --test folders repeat::", "PASS", LATER, "one .", ".",
     "FAIL crates/folders/tests/folders/repeat.rs (exit 1)", [], False, False, True, True),
    ("one crates/folders --test folders other::", "PASS", LATER, "one .", ".",
     "FAIL crates/folders/tests/folders/repeat.rs (exit 1)", [], False, False, False, True),
    ("one crates/folders/tests/folders", "PASS", LATER, "one crates/folders", "crates/folders",
     "FAIL crates/folders/tests/folders/repeat.rs (exit 1)", [], False, False, False, True),
    ("one crates/folders --test folders repeat:: group=integration", "PASS", LATER, "one crates/folders", "crates/folders",
     "FAIL crates/folders/tests/folders/repeat.rs (exit 1)", [], False, False, False, True),
    ("one crates/folders --test folders repeat:: group=integration", "PASS", LATER, "one crates/folders group=integration", "crates/folders",
     "FAIL crates/folders/tests/folders/repeat.rs (exit 1)", [], False, False, True, True),
    ("one crates/folders/tests/folders/root.rs group=integration", "PASS", LATER, "one crates/folders/tests/folders test-group=integration", "crates/folders/tests/folders",
     "FAIL crates/folders/tests/folders/root.rs (exit 1)", [], False, False, True, True),
    ("one crates/folders --test root test-group=integration", "PASS", LATER, "one crates/folders/tests/folders test-group=integration", "crates/folders/tests/folders",
     "FAIL crates/folders/tests/folders/root.rs (exit 1)", [], False, False, False, True),
    ("one crates/folders/tests/folders/repeat.rs group=integration", "PASS", LATER, "one . test-group=integration", ".",
     "FAIL crates/folders/tests/folders/repeat.rs (exit 1)", [], False, False, True, True),
    ("one crates/folders --test root", "PASS", LATER, "one crates/folders/tests/folders test-group=integration", "crates/folders/tests/folders",
     "FAIL crates/folders/tests/folders/root.rs (exit 1)", [], False, False, False, True),
    ("one crates/folders --test other repeat:: group=integration", "PASS", LATER, "one crates/folders", "crates/folders",
     "FAIL crates/folders/tests/folders/repeat.rs (exit 1)", [], False, False, False, True),
    ("one crates/other --test t x:: group=integration", "PASS", LATER, "one crates/folders", "crates/folders",
     "FAIL crates/other/tests/t/x.rs (exit 1)", [], False, False, False, True),
    ("one crates/folders --test folders repeat:: group=integration env:CODETEAM_KINDS_BY_NAME=1", "PASS", LATER,
     "one crates/folders", "crates/folders", "FAIL crates/folders/tests/folders/repeat.rs (exit 1)", [], False, False, False, True),
    ("one crates/folders/tests/repeat", "PASS", LATER, "one crates/folders/tests", "crates/folders/tests",
     "FAIL crates/folders/tests/repeat.rs (exit 1)", [], False, False, True, False),
    ("one crates/folders/tests/repeat group=integration", "PASS", LATER, "one crates/folders/tests group=integration", "crates/folders/tests",
     "FAIL crates/folders/tests/repeat.rs (exit 1)", [], False, False, True, False),
    ("one crates/folders/tests/repeat group=integration", "PASS", LATER, "one crates/folders/tests", "crates/folders/tests",
     "FAIL crates/folders/tests/repeat.rs (exit 1)", [], False, False, False, False),
    ("one crates/folders/tests/other", "PASS", LATER, "one crates/folders/tests", "crates/folders/tests",
     "FAIL crates/folders/tests/repeat.rs (exit 1)", [], False, False, False, False),
], ids=["filtered", "narrow", "dot-narrow", "absolute-narrow", "absolute-tail", "other-file", "wider", "root", "dot-wider",
        "filtered-wider", "deleted", "other-group", "same-group", "earlier", "later-fail", "no-pass", "bad-record",
        "root-absolute-tail", "same-time", "existing-recorded", "rust-nested-match", "rust-nested-wider-dir", "rust-nested-other-filter",
        "rust-nested-whole-target", "rust-nested-target-other-group", "rust-nested-target-same-group",
        "rust-test-root-same-group", "rust-test-root-crate-form-integration", "rust-nested-file-wider-integration",
        "rust-test-root-other-group", "rust-nested-other-dir-integration",
        "rust-target-outside-dir", "rust-nested-target-other-env", "rust-top-level-non-own-unit",
        "rust-top-level-non-own-integration", "rust-top-level-non-own-other-group", "rust-top-level-non-own-other-stem"])
def test_lane_whole_unlocked(zone_ports, repo, pass_key, result, time, key, directory, tail, failing_files, delete, bad, expected, own_makefile):
    if directory.startswith("crates/") or tail.startswith("FAIL crates/"):
        zone_ports.files.ensure_folder(repo / "crates/folders/tests/folders")
        zone_ports.files.write_atomic(repo / "crates/folders/Cargo.toml", '[package]\nname = "folders"\n[[test]]\nname = "root"\npath = "tests/folders/root.rs"\n')
        zone_ports.files.write_atomic(repo / "crates/folders/tests/folders/main.rs", "mod repeat;\n")
        zone_ports.files.write_atomic(repo / "crates/folders/tests/folders/repeat.rs", "test")
        zone_ports.files.write_atomic(repo / "crates/folders/tests/repeat.rs", "test")
        zone_ports.files.write_atomic(repo / "crates/folders/tests/folders/root.rs", "test")
        zone_ports.files.ensure_folder(repo / "crates/other/tests/t")
        zone_ports.files.write_atomic(repo / "crates/other/tests/t/x.rs", "test")
        if own_makefile:
            zone_ports.files.write_atomic(repo / "Makefile", "test-one:\n\t@true\n")
    if pass_key is not None:
        zone_ports.files.write_atomic(repo / ".test-record-p.json", json.dumps({"key": pass_key.format(root=repo), "result": result, "time": time}))
    if delete:
        zone_ports.files.remove(repo / "pk/A/test_a.py")
    if bad:
        zone_ports.files.write_atomic(repo / ".test-record-bad.json", "{not json")
    rec = {"key": key, "result": "FAIL", "time": FAIL_TIME, "tail": [tail.format(root=repo)]}
    if failing_files:
        rec["failing_files"] = failing_files
    assert lane_whole_unlocked(repo, key, directory, rec, key_parts, key_groups, ports=zone_ports) is expected
