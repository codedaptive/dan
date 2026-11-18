import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from status_counts.when import when


LOCAL = timezone(timedelta(hours=-6))


@pytest.mark.parametrize("text", ["2026-11-18T19:49:00Z", "2026-11-18T13:49:00-06:00"])
def test_offset_timestamps_represent_the_same_instant(text):
    assert when(text, LOCAL) == datetime(2026, 11, 18, 19, 49, tzinfo=timezone.utc)


@pytest.mark.parametrize("text", ["2026-11-18 13:49", "2026-11-18T13:49:00"])
def test_naive_timestamps_use_the_supplied_local_timezone(text):
    assert when(text, LOCAL) == datetime(2026, 11, 18, 19, 49, tzinfo=timezone.utc)


@pytest.mark.parametrize("text", [None, "", "garbage"])
def test_unparseable_time_is_none(text):
    assert when(text, LOCAL) is None
