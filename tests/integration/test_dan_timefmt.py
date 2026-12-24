# codechi:test zit
from time import struct_time

import pytest

from dan.timefmt.display import clock_text
from dan.timefmt.duration import age, duration, timer
from dan.timefmt.epoch import epoch, iso_epoch
from dan.timefmt.utc import utc_epoch


@pytest.mark.parametrize("stamp, expected", [
    ("1970-01-01T00:00:00Z", 0), ("1969-12-31T19:00:01.250-05:00", 1.25),
    ("1970-01-01T00:00:00+01:00", -3600), ("invalid", None), (None, None), (123, None),
])
def test_epoch(stamp, expected):
    assert epoch(stamp) == expected


def test_session_epoch():
    assert iso_epoch("1970-01-01T00:00:00Z", expand_z=True) == 0
    assert iso_epoch("1970-01-01T01:00:01.5+01:00", expand_z=True) == 1.5
    with pytest.raises(ValueError):
        iso_epoch("invalid", expand_z=True)


@pytest.mark.parametrize("seconds, expected", [(59.9, "59s"), (60, "1m00s"), (3601, "1h00m")])
def test_age(seconds, expected):
    assert age(seconds) == expected


@pytest.mark.parametrize("seconds, expected", [(None, "?"), (-1, "0:00"), (3599.5, "59:59"), (3900, "1h05")])
def test_timer(seconds, expected):
    assert timer(seconds) == expected


# Times that are not RFC 3339 UTC in the extended form, or not a real calendar time, or not ASCII digits.
BAD_TIMES = {
    "minus_zero": "2026-11-20T12:00:00-00:00", "basic_offset": "2026-11-20T12:00:00+0000",
    "basic_form": "20261120T120000Z", "plus_one": "2026-11-20T12:00:00+01:00", "second_60": "2026-11-20T12:00:60Z",
    "second_61": "2026-11-20T23:59:61Z",
    "non_ascii_year": "٢٠٢٦-11-20T12:00:00Z", "non_ascii_month": "2026-١١-20T12:00:00Z",
    "non_ascii_day": "2026-11-٢٠T12:00:00Z", "non_ascii_hour": "2026-11-20T١٢:00:00Z",
    "non_ascii_minute": "2026-11-20T12:٠٠:00Z", "non_ascii_second": "2026-11-20T12:00:٠٠Z",
    "non_ascii_fraction": "2026-11-20T12:00:00.٥Z", "month_out_of_range": "2026-13-20T12:00:00Z",
}
# RFC 3339 UTC spellings that are accepted, with the epoch each gives.
GOOD_TIMES = {
    "lowercase_t": ("2026-11-20t12:00:00Z", 1795176000.0),
    "space_separator": ("2026-11-20 12:00:00Z", 1795176000.0),
    "lowercase_z": ("2026-11-20T12:00:00z", 1795176000.0),
    "lowercase_t_and_z": ("2026-11-20t12:00:00z", 1795176000.0),
    "space_plus_zero": ("2026-11-20 12:00:00+00:00", 1795176000.0),
    "fraction": ("2026-11-20T12:00:00.25Z", 1795176000.25),
    "leap_second": ("2026-11-20T23:59:60Z", 1795219199.0),
    "fractional_leap_second": ("2026-11-20T23:59:60.5Z", 1795219199.5),
    # Truncated to microseconds, so it stays on 2026-11-20.
    "fraction_beyond_microseconds_at_day_end": ("2026-11-20T23:59:59.9999999Z", 1795219199.999999),
}


@pytest.mark.parametrize("stamp,expected", [
    *(pytest.param(stamp, None, id=name) for name, stamp in BAD_TIMES.items()),
    *(pytest.param(stamp, expected, id=name) for name, (stamp, expected) in GOOD_TIMES.items()),
])
def test_utc_epoch(stamp, expected):
    assert utc_epoch(stamp) == expected


@pytest.mark.parametrize("seconds,expected", [
    (None, "?"), (-5, "0s"), (59.9, "59s"), (61, "1m"), (3900, "1h05m"), (90000, "1d1h"),
])
def test_duration(seconds, expected):
    assert duration(seconds) == expected


def test_clock_text():
    reading = struct_time((2026, 1, 2, 3, 4, 5, 4, 2, 0))
    assert clock_text(reading) == "03:04"
    assert clock_text(reading, True) == "03:04:05"
