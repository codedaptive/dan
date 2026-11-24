"""Squash approval matching against real S-2 and landing records."""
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
    "commit_record, approval_commit, zone, published, held",
    [
        pytest.param(None, "def456", "cli", False, False, id="fallback_unpublished_cli"),
        pytest.param(None, "def456", "cli", True, True, id="fallback_published_cli"),
        pytest.param(None, "def456", "zeta", False, True, id="fallback_unpublished_other_zone"),
        pytest.param("abc123 def456\n", "0aa111", "cli", False, True, id="earlier_commit"),
        pytest.param("abc123 def456\n", "def456", "cli", False, False, id="matching_commit"),
    ],
)
def test_squash_held_approval(tmp_path, commit_record, approval_commit, zone, published, held):
    land, jj = tmp_path / "land", tmp_path / ".jj"
    land.mkdir()
    jj.mkdir()
    old = dt.datetime.fromisoformat("2026-11-15T04:00:00+00:00").timestamp()
    now = dt.datetime.fromisoformat("2026-11-15T12:00:00+00:00").timestamp()
    squash_held_test_record(jj, "cli", "abc123", old)
    if commit_record is not None:
        (jj / "codeteam-commit-zone%2Fcli").write_text(commit_record)
    approval = {"commit_id": approval_commit, "zone": zone, "approved": "2026-11-15T05:00:00+00:00",
                "how": "review", "previous": None}
    if published:
        approval["published"] = True
    squash_held_test_land_file(land, f"approvals/{approval_commit}.json", json.dumps(approval))
    expected = [squash_held_test_no_send_back_line("cli", "abc123", old)] if held else []
    assert squash_held(land, jj, now) == expected
