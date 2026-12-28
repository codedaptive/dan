# codechi:test zut
import os

import pytest

from dan.program.zone import zone_ports
from dan.zone.load_span import LoadSpan


@pytest.mark.parametrize(
    "readings, expected",
    [
        pytest.param(
            [(1.04, 10.0, 20.0), (2.96, 30.0, 40.0)],
            {"load_at_start": 1.0, "load_at_end": 3.0, "load_mean": 2.0},
            id="getloadavg",
        ),
        pytest.param(
            None,
            {"load_at_start": None, "load_at_end": None, "load_mean": None},
            id="no-getloadavg",
        ),
    ],
)
def test_zone_load_span(monkeypatch, readings, expected):
    if readings is None:
        monkeypatch.delattr(os, "getloadavg", raising=False)
    else:
        samples = iter(readings)
        monkeypatch.setattr(os, "getloadavg", lambda: next(samples), raising=False)
    try:
        ports = zone_ports()
        span = LoadSpan(ports.load)
        span.sample()
        got = span.record()
    except AttributeError as error:
        got = type(error).__name__
    assert got == expected
