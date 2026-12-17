# codechi:test rit
from datetime import UTC, datetime

import pytest

from dan.model.errors import ClockError
from dan.timefmt.stamp import Stamp, stamp


def test_default_stamp():
    parsed = datetime.fromisoformat(stamp(1.25))
    assert parsed.utcoffset() is not None and parsed.timestamp() == 1


def test_local_stamps():
    # Zero is an explicit epoch, even though it is falsey.
    local = datetime.fromtimestamp(0, UTC).astimezone()
    expected = {
        Stamp.LOCAL: local.isoformat(timespec="seconds"),
        Stamp.NAIVE: local.replace(tzinfo=None).isoformat(timespec="seconds"),
        Stamp.LEDGER: local.replace(tzinfo=None).isoformat(timespec="minutes"),
        Stamp.DATE: local.date().isoformat(),
        Stamp.LOG: f"{local:%Y-%m-%d %H:%M:%S}",
        Stamp.MESSAGE: f"{local:%Y-%m-%d %H:%M}",
        Stamp.IDLE: f"{local:%m-%d %H:%M}",
        Stamp.TICKET: f"{local:%Y%m%d-%H%M%S}",
        Stamp.SNAPSHOT: f"{local:%m%d%H%M%S}",
        Stamp.MINUTE: f"{local:%H:%M}",
        Stamp.SECOND: f"{local:%H:%M:%S}",
    }
    assert {style: stamp(0, style) for style in expected} == expected


def test_utc_stamps():
    assert stamp(0, Stamp.UTC) == "1970-01-01T00:00:00Z"
    assert stamp(1, Stamp.PATCH) == "19700101T000001Z"
    assert stamp(1.25, Stamp.RUN) == "1970-01-01T00:00:01+00:00"
    assert stamp(0, Stamp.METRICS) == "1970-01-01T00:00:00+00:00"
    assert stamp(1.25, Stamp.METRICS) == "1970-01-01T00:00:01.250000+00:00"


@pytest.mark.parametrize("at", [float("nan"), float("inf"), 1e30])
def test_invalid_stamp(at):
    with pytest.raises(ClockError):
        stamp(at)
