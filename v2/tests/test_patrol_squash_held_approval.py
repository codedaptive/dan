"""Squash approval matching against real S-2, commit and approval records."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.squash_held import squash_held  # noqa: E402
from conftest import (integration_module, squash_held_test_land_file,
                      squash_held_test_no_send_back_line, squash_held_test_record)  # noqa: E402

pytestmark = integration_module


@pytest.mark.parametrize(
    "commit_record, approval_commit, zone, published, expected_line",
    [
        pytest.param(None, "def456", "cli", False, None, id="fallback_unpublished_cli"),
        pytest.param(None, "def456", "cli", True, "no_approval", id="fallback_published_cli"),
        pytest.param(None, "def456", "zeta", False, "no_approval", id="fallback_unpublished_other_zone"),
        pytest.param("abc123 def456\n", "0aa111", "cli", False,
                     "cli: SQUASH HELD abc123, out and not approved, untouched since {mtime}: "
                     "approved at 0aa111, not at its commit def456; waits on codeteam-land approve to keep "
                     "that approval, or on Kong's review of def456. Find out why; codeteam does not ask again.",
                     id="earlier_commit"),
        pytest.param("abc123 def456\n", "def456", "cli", False, None, id="matching_commit"),
        pytest.param("abc123 def456\n", "def456", "cli", True, None, id="matching_commit_published"),
        pytest.param("abc123 def456\n", "0aa111", "cli", True, "no_approval", id="earlier_commit_published"),
    ],
)
def test_squash_held_approval(tmp_path, commit_record, approval_commit, zone, published, expected_line):
    land, records = tmp_path / "land", tmp_path / ".git"
    land.mkdir()
    records.mkdir()
    old = dt.datetime.fromisoformat("2026-11-15T04:00:00+00:00").timestamp()
    now = dt.datetime.fromisoformat("2026-11-15T12:00:00+00:00").timestamp()
    squash_held_test_record(records, "cli", "abc123", old)
    if commit_record is not None:
        (records / "codeteam-commit-zone%2Fcli").write_text(commit_record)
    approval = {"commit_id": approval_commit, "zone": zone, "approved": "2026-11-15T05:00:00+00:00",
                "how": "review", "previous": None}
    if published:
        approval["published"] = True
    squash_held_test_land_file(land, f"approvals/{approval_commit}.json", json.dumps(approval))
    if expected_line == "no_approval":
        expected_line = squash_held_test_no_send_back_line("cli", "abc123", old)
    elif expected_line is not None:
        expected_line = expected_line.format(mtime=dt.datetime.fromtimestamp(old).astimezone().isoformat(timespec="seconds"))
    assert squash_held(land, records, now) == ([expected_line] if expected_line is not None else [])
