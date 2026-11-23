"""A squash left without a landing decision is reported once per unchanged touch."""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import quote

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import patrol  # noqa: E402
from codeteam2 import squash_held as sh  # noqa: E402


@pytest.mark.parametrize("folder", ["approvals", "withdrawn"])
def test_squash_held_excluded_by_record(tmp_path, folder):
    land, jj = tmp_path / "land", tmp_path / ".jj"
    land.mkdir()
    jj.mkdir()
    record = jj / f"codeteam-squash-{quote('zone/cli', safe='')}"
    record.write_text("abc123\n")
    old = dt.datetime.fromisoformat("2026-11-15T04:00:00+00:00").timestamp()
    os.utime(record, (old, old))
    (land / folder).mkdir()
    (land / folder / "abc123.json").write_text("not json")
    now = dt.datetime.fromisoformat("2026-11-15T12:00:00+00:00").timestamp()
    assert sh.squash_held(land, jj, now) == []


class SquashHeldTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.land = self.root / "land"
        self.jj = self.root / ".jj"
        self.land.mkdir()
        self.jj.mkdir()
        self.now = dt.datetime.fromisoformat("2026-11-15T12:00:00+00:00").timestamp()
        self.old = dt.datetime.fromisoformat("2026-11-15T04:00:00+00:00").timestamp()

    def record(self, zone="cli", cid="abc123", touched=None):
        path = self.jj / f"codeteam-squash-{quote('zone/' + zone, safe='')}"
        path.write_text(cid + "\n")
        stamp = self.old if touched is None else touched
        os.utime(path, (stamp, stamp))
        return path

    def land_file(self, name, content):
        path = self.land / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def send_back(self, when, findings=None, cid="abc123"):
        self.land_file(f"sent-back/{cid}.json", json.dumps({
            "change_id": cid, "commit_id": "commit", "zone": "cli",
            "findings": findings if findings is not None else [],
            "time": when, "previous_approval": None,
        }))

    def no_send_back_line(self, zone="cli", cid="abc123", touched=None):
        stamp = self.old if touched is None else touched
        rendered = dt.datetime.fromtimestamp(stamp).astimezone().isoformat(timespec="seconds")
        return (f"{zone}: SQUASH HELD {cid}, out and not approved, untouched since {rendered}: "
                "waits on Kong's review (no approval or send-back recorded). Find out why; "
                "codeteam does not ask again.")

    def sent_back_line(self, touched, when, count):
        rendered = dt.datetime.fromtimestamp(touched).astimezone().isoformat(timespec="seconds")
        return (f"cli: SQUASH HELD abc123, out and not approved, untouched since {rendered}: "
                f"sent back by Kong at {when} with {count} finding(s); waits on the zone to fix them "
                "and squash again. Find out why; codeteam does not ask again.")

    def test_approval_by_zone_excludes_only_unpublished_squash(self):
        self.record()
        for zone, published, expected in [("cli", False, []), ("cli", True, [self.no_send_back_line()]),
                                          ("zeta", False, [self.no_send_back_line()])]:
            with self.subTest(zone=zone, published=published):
                approval = {"commit_id": "def456", "zone": zone,
                            "approved": "2026-11-15T05:00:00+00:00",
                            "how": "review", "previous": None}
                if published:
                    approval["published"] = True
                self.land_file("approvals/def456.json", json.dumps(approval))
                self.assertEqual(sh.squash_held(self.land, self.jj, self.now), expected)

    def test_held_squash_is_reported_with_exact_line(self):
        self.record()
        self.assertEqual(sh.squash_held(self.land, self.jj, self.now), [self.no_send_back_line()])

    def test_recent_squash_is_not_reported(self):
        self.record(touched=self.now - 119 * 60)
        self.assertEqual(sh.squash_held(self.land, self.jj, self.now), [])

    def test_exactly_two_hours_is_reported(self):
        touched = self.now - 2 * 3600
        self.record(touched=touched)
        self.assertEqual(sh.squash_held(self.land, self.jj, self.now),
                         [self.no_send_back_line(touched=touched)])

    def test_custom_hours_controls_threshold(self):
        self.record(touched=self.now - 3 * 3600)
        self.assertEqual(sh.squash_held(self.land, self.jj, self.now, hours=4), [])

    def test_published_change_is_excluded_even_with_bad_and_blank_rows(self):
        self.record()
        row = {"time": "2026-11-15T03:00:00+00:00", "commit": "commit", "change_id": "abc123", "zone": "cli"}
        self.land_file("v55-published.jsonl", "\nnot json\n" + json.dumps(row) + "\n")
        self.assertEqual(sh.squash_held(self.land, self.jj, self.now), [])

    def test_other_published_change_does_not_exclude_held_squash(self):
        self.record()
        self.land_file("v55-published.jsonl", json.dumps({"time": "2026-11-15T03:00:00+00:00",
                                                        "commit": "commit", "change_id": "other", "zone": "cli"}))
        self.assertEqual(sh.squash_held(self.land, self.jj, self.now), [self.no_send_back_line()])

    def test_current_landing_is_excluded(self):
        self.record()
        self.land_file("v55-landing.json", json.dumps({"change_id": "abc123"}))
        self.assertEqual(sh.squash_held(self.land, self.jj, self.now), [])

    def test_different_landing_does_not_exclude_squash(self):
        self.record()
        self.land_file("v55-landing.json", json.dumps({"change_id": "other"}))
        self.assertEqual(sh.squash_held(self.land, self.jj, self.now), [self.no_send_back_line()])

    def test_blank_squash_records_are_skipped(self):
        self.record(cid="  \t")
        self.assertEqual(sh.squash_held(self.land, self.jj, self.now), [])

    def test_non_squash_files_and_directories_are_ignored(self):
        self.record()
        (self.jj / "codeteam-zit-zone%2Fother").write_text("other\n")
        (self.jj / "codeteam-squash-zone%2Fdirectory").mkdir()
        self.assertEqual(sh.squash_held(self.land, self.jj, self.now), [self.no_send_back_line()])

    def test_missing_jj_directory_returns_empty(self):
        self.assertEqual(sh.squash_held(self.land, self.root / "missing-jj", self.now), [])

    def test_missing_land_directory_returns_empty(self):
        self.record()
        self.assertEqual(sh.squash_held(self.root / "missing-land", self.jj, self.now), [])

    def test_sent_back_newer_than_record_controls_touch_and_wording(self):
        self.record()
        when = "2026-11-15T04:43:00+00:00"
        self.send_back(when, [{"where": "a", "severity": "high", "what": "fix"},
                              {"where": "b", "severity": "low", "what": "fix"}])
        touched = dt.datetime.fromisoformat(when).timestamp()
        self.assertEqual(sh.squash_held(self.land, self.jj, self.now),
                         [self.sent_back_line(touched, when, 2)])

    def test_recent_sent_back_defers_an_old_squash(self):
        self.record()
        self.send_back("2026-11-15T11:00:00+00:00")
        self.assertEqual(sh.squash_held(self.land, self.jj, self.now), [])

    def test_newer_record_mtime_controls_touch_but_preserves_sent_back_wording(self):
        touched = dt.datetime.fromisoformat("2026-11-15T08:00:00+00:00").timestamp()
        self.record(touched=touched)
        when = "2026-11-15T04:43:00+00:00"
        self.send_back(when, [{"where": "a", "severity": "high", "what": "fix"}])
        self.assertEqual(sh.squash_held(self.land, self.jj, self.now),
                         [self.sent_back_line(touched, when, 1)])

    def test_unparseable_sent_back_falls_back_to_mtime(self):
        self.record()
        self.land_file("sent-back/abc123.json", "not json")
        self.assertEqual(sh.squash_held(self.land, self.jj, self.now), [self.no_send_back_line()])

    def test_lines_follow_record_filename_order(self):
        self.record(zone="zeta", cid="last")
        self.record(zone="cli", cid="first")
        self.assertEqual(sh.squash_held(self.land, self.jj, self.now),
                         [self.no_send_back_line("cli", "first"), self.no_send_back_line("zeta", "last")])

    def test_unchanged_squash_has_identical_line_on_later_patrol(self):
        self.record()
        first = sh.squash_held(self.land, self.jj, self.now)
        self.assertEqual(first, [self.no_send_back_line()])
        self.assertEqual(sh.squash_held(self.land, self.jj, self.now + 3600), first)

    def test_new_sent_back_changes_line_once(self):
        self.record()
        first_when = "2026-11-15T04:43:00+00:00"
        second_when = "2026-11-15T05:43:00+00:00"
        self.send_back(first_when)
        first = sh.squash_held(self.land, self.jj, self.now)
        self.assertEqual(first, [self.sent_back_line(dt.datetime.fromisoformat(first_when).timestamp(), first_when, 0)])
        self.send_back(second_when, [{"where": "x", "severity": "high", "what": "fix"}])
        second = sh.squash_held(self.land, self.jj, self.now)
        self.assertEqual(second, [self.sent_back_line(dt.datetime.fromisoformat(second_when).timestamp(), second_when, 1)])
        self.assertNotEqual(first, second)
        self.assertEqual(sh.squash_held(self.land, self.jj, self.now + 3600), second)

    def test_squash_held_wakes_patrol(self):
        self.assertIn("SQUASH HELD", patrol.WAKES)


if __name__ == "__main__":
    unittest.main()
