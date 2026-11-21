import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from status_counts.when import when


LOCAL = timezone(timedelta(hours=-6))


@pytest.mark.parametrize("text, expected", [
    pytest.param("2026-11-18T19:49:00Z", datetime(2026, 11, 18, 19, 49, tzinfo=timezone.utc), id="utc"),
    pytest.param("2026-11-18T13:49:00-06:00", datetime(2026, 11, 18, 19, 49, tzinfo=timezone.utc), id="offset"),
    pytest.param("2026-11-18 13:49", datetime(2026, 11, 18, 19, 49, tzinfo=timezone.utc), id="naive-space"),
    pytest.param("2026-11-18T13:49:00", datetime(2026, 11, 18, 19, 49, tzinfo=timezone.utc), id="naive-iso"),
    pytest.param(None, None, id="none"),
    pytest.param("", None, id="empty"),
    pytest.param("garbage", None, id="invalid"),
])
def test_when(text, expected):
    actual = when(text, LOCAL)
    if expected is None:
        assert actual is None
    else:
        assert actual == expected
