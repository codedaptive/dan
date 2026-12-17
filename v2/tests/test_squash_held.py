# codechi:test rit
"""A squash left without a landing decision is reported once per unchanged touch."""
import datetime as dt
import json
import unittest
from pathlib import Path
from urllib.parse import quote

import pytest
from dan.model.patrol import WAKES
from dan.patrol import squash_held as sh
from dan.testing.patrol import patrol_inputs
from dan.testing.patrol_records import (
    squash_held_test_land_file,
    squash_held_test_no_send_back_line,
    squash_held_test_record,
)

_OLD = dt.datetime.fromisoformat("2026-11-15T04:00:00+00:00").timestamp()
_HELD_LINE = squash_held_test_no_send_back_line("cli", "abc123", _OLD)


@pytest.mark.parametrize("landing, expected", [
    pytest.param('{"batch": [{"change_id": "other"}, {"change_id": "abc123"}], '
                 '"position": 1, "base": "base", "changed": [], "time": "2026-11-15T11:00:00+00:00"}',
                 [], id="batch-member"),
    pytest.param('{"change_id": "abc123"}', [], id="single-match"),
    pytest.param('{"change_id": "other"}', [_HELD_LINE], id="single-other"),
    pytest.param('{"batch": [{"change_id": "other"}], "position": 1, "base": "base", '
                 '"changed": [], "time": "2026-11-15T11:00:00+00:00"}', [_HELD_LINE], id="batch-other"),
    pytest.param("not json", [_HELD_LINE], id="unreadable"),
    pytest.param('{"position": 1}', [_HELD_LINE], id="no-change-id"),
])
def test_squash_held_landing_records(tmp_path, landing, expected):
    ports = patrol_inputs(tmp_path)
    land, records = tmp_path / "land", tmp_path / ".git"
    ports.files.ensure_folder(land)
    ports.files.ensure_folder(records)
    squash_held_test_record(ports.files, records, "cli", "abc123", _OLD)
    squash_held_test_land_file(ports.files, land, "v55-landing.json", landing)
    now = dt.datetime.fromisoformat("2026-11-15T12:00:00+00:00").timestamp()
    assert sh.squash_held(ports.files, land, records, now) == expected


@pytest.mark.parametrize("folder", ["approvals", "withdrawn"])
def test_squash_held_excluded_by_record(tmp_path, folder):
    ports = patrol_inputs(tmp_path)
    land, records = tmp_path / "land", tmp_path / ".git"
    ports.files.ensure_folder(land)
    ports.files.ensure_folder(records)
    record = records / f"codeteam-squash-{quote('zone/cli', safe='')}"
    old = dt.datetime.fromisoformat("2026-11-15T04:00:00+00:00").timestamp()
    ports.clock.wall_ns = round(old * 1_000_000_000)
    ports.files.write_text(record, "abc123\n")
    ports.files.ensure_folder((land / folder))
    ports.files.write_text((land / folder / "abc123.json"), "not json")
    now = dt.datetime.fromisoformat("2026-11-15T12:00:00+00:00").timestamp()
    assert sh.squash_held(ports.files, land, records, now) == []


class SquashHeldTest(unittest.TestCase):
    def setUp(self):
        self.ports = patrol_inputs()
        self.root = Path("/team")
        self.land = self.root / "land"
        self.records = self.root / ".git"
        self.ports.files.ensure_folder(self.land)
        self.ports.files.ensure_folder(self.records)
        self.now = dt.datetime.fromisoformat("2026-11-15T12:00:00+00:00").timestamp()
        self.old = dt.datetime.fromisoformat("2026-11-15T04:00:00+00:00").timestamp()

    def record(self, zone="cli", cid="abc123", touched=None):
        return squash_held_test_record(self.ports.files, self.records, zone, cid, self.old if touched is None else touched)

    def land_file(self, name, content):
        squash_held_test_land_file(self.ports.files, self.land, name, content)

    def send_back(self, when, findings=None, cid="abc123"):
        self.land_file(f"sent-back/{cid}.json", json.dumps({
            "change_id": cid, "commit_id": "commit", "zone": "cli",
            "findings": findings if findings is not None else [],
            "time": when, "previous_approval": None,
        }))

    def no_send_back_line(self, zone="cli", cid="abc123", touched=None):
        return squash_held_test_no_send_back_line(zone, cid, self.old if touched is None else touched)

    def sent_back_line(self, touched, when, count):
        rendered = dt.datetime.fromtimestamp(touched).astimezone().isoformat(timespec="seconds")
        return (f"cli: SQUASH HELD abc123, out and not approved, untouched since {rendered}: "
                f"sent back by Kong at {when} with {count} finding(s); waits on the zone to fix them "
                "and squash again. Find out why; codeteam does not ask again.")

    def test_recent_squash_is_not_reported(self):
        self.record(touched=self.now - 119 * 60)
        self.assertEqual(sh.squash_held(self.ports.files, self.land, self.records, self.now), [])

    def test_exactly_two_hours_is_reported(self):
        touched = self.now - 2 * 3600
        self.record(touched=touched)
        self.assertEqual(sh.squash_held(self.ports.files, self.land, self.records, self.now),
                         [self.no_send_back_line(touched=touched)])

    def test_custom_hours_controls_threshold(self):
        self.record(touched=self.now - 3 * 3600)
        self.assertEqual(sh.squash_held(self.ports.files, self.land, self.records, self.now, hours=4), [])

    def test_published_change_is_excluded_even_with_bad_and_blank_rows(self):
        self.record()
        row = {"time": "2026-11-15T03:00:00+00:00", "commit": "commit", "change_id": "abc123", "zone": "cli"}
        self.land_file("v55-published.jsonl", "\nnot json\n" + json.dumps(row) + "\n")
        self.assertEqual(sh.squash_held(self.ports.files, self.land, self.records, self.now), [])

    def test_other_published_change_does_not_exclude_held_squash(self):
        self.record()
        self.land_file("v55-published.jsonl", json.dumps({"time": "2026-11-15T03:00:00+00:00",
                                                        "commit": "commit", "change_id": "other", "zone": "cli"}))
        self.assertEqual(sh.squash_held(self.ports.files, self.land, self.records, self.now), [self.no_send_back_line()])

    def test_blank_squash_records_are_skipped(self):
        self.record(cid="  \t")
        self.assertEqual(sh.squash_held(self.ports.files, self.land, self.records, self.now), [])

    def test_non_squash_files_and_directories_are_ignored(self):
        self.record()
        self.ports.files.write_text((self.records / "codeteam-zit-zone%2Fother"), "other\n")
        self.ports.files.ensure_folder((self.records / "codeteam-squash-zone%2Fdirectory"))
        self.assertEqual(sh.squash_held(self.ports.files, self.land, self.records, self.now), [self.no_send_back_line()])

    def test_missing_records_directory_returns_empty(self):
        self.assertEqual(sh.squash_held(self.ports.files, self.land, self.root / "missing-records", self.now), [])

    def test_missing_land_directory_returns_empty(self):
        self.record()
        self.assertEqual(sh.squash_held(self.ports.files, self.root / "missing-land", self.records, self.now), [])

    def test_sent_back_newer_than_record_controls_touch_and_wording(self):
        self.record()
        when = "2026-11-15T04:43:00+00:00"
        self.send_back(when, [{"where": "a", "severity": "high", "what": "fix"},
                              {"where": "b", "severity": "low", "what": "fix"}])
        touched = dt.datetime.fromisoformat(when).timestamp()
        self.assertEqual(sh.squash_held(self.ports.files, self.land, self.records, self.now),
                         [self.sent_back_line(touched, when, 2)])

    def test_recent_sent_back_defers_an_old_squash(self):
        self.record()
        self.send_back("2026-11-15T11:00:00+00:00")
        self.assertEqual(sh.squash_held(self.ports.files, self.land, self.records, self.now), [])

    def test_newer_record_mtime_controls_touch_but_preserves_sent_back_wording(self):
        touched = dt.datetime.fromisoformat("2026-11-15T08:00:00+00:00").timestamp()
        self.record(touched=touched)
        when = "2026-11-15T04:43:00+00:00"
        self.send_back(when, [{"where": "a", "severity": "high", "what": "fix"}])
        self.assertEqual(sh.squash_held(self.ports.files, self.land, self.records, self.now),
                         [self.sent_back_line(touched, when, 1)])

    def test_unparseable_sent_back_falls_back_to_mtime(self):
        self.record()
        self.land_file("sent-back/abc123.json", "not json")
        self.assertEqual(sh.squash_held(self.ports.files, self.land, self.records, self.now), [self.no_send_back_line()])

    def test_lines_follow_record_filename_order(self):
        self.record(zone="zeta", cid="last")
        self.record(zone="cli", cid="first")
        self.assertEqual(sh.squash_held(self.ports.files, self.land, self.records, self.now),
                         [self.no_send_back_line("cli", "first"), self.no_send_back_line("zeta", "last")])

    def test_unchanged_squash_has_identical_line_on_later_patrol(self):
        self.record()
        first = sh.squash_held(self.ports.files, self.land, self.records, self.now)
        self.assertEqual(first, [self.no_send_back_line()])
        self.assertEqual(sh.squash_held(self.ports.files, self.land, self.records, self.now + 3600), first)

    def test_new_sent_back_changes_line_once(self):
        self.record()
        first_when = "2026-11-15T04:43:00+00:00"
        second_when = "2026-11-15T05:43:00+00:00"
        self.send_back(first_when)
        first = sh.squash_held(self.ports.files, self.land, self.records, self.now)
        self.assertEqual(first, [self.sent_back_line(dt.datetime.fromisoformat(first_when).timestamp(), first_when, 0)])
        self.send_back(second_when, [{"where": "x", "severity": "high", "what": "fix"}])
        second = sh.squash_held(self.ports.files, self.land, self.records, self.now)
        self.assertEqual(second, [self.sent_back_line(dt.datetime.fromisoformat(second_when).timestamp(), second_when, 1)])
        self.assertNotEqual(first, second)
        self.assertEqual(sh.squash_held(self.ports.files, self.land, self.records, self.now + 3600), second)

    def test_squash_held_wakes_patrol(self):
        self.assertIn("SQUASH HELD", WAKES)
