# codechi:test zut
"""The seat's bounded, non-mutating earlier-session list."""
import copy

import pytest


@pytest.mark.parametrize("rec,sid,expected", [
    pytest.param({"sid": "old"}, "new", [{"sid": "old", "ended_at": 42.0}], id="replacement"),
    pytest.param({"sid": "current", "earlier_sids": [{"sid": "old", "ended_at": 12.0}]}, "current",
                 [{"sid": "old", "ended_at": 12.0}], id="same-sid"),
    pytest.param({"sid": "current", "earlier_sids": [
        {"sid": "s00", "ended_at": 0.0}, {"sid": "s01", "ended_at": 1.0},
        {"sid": "s02", "ended_at": 2.0}, {"sid": "s03", "ended_at": 3.0},
        {"sid": "s04", "ended_at": 4.0}, {"sid": "s05", "ended_at": 5.0},
        {"sid": "s06", "ended_at": 6.0}, {"sid": "s07", "ended_at": 7.0},
        {"sid": "s08", "ended_at": 8.0}, {"sid": "s09", "ended_at": 9.0},
        {"sid": "s10", "ended_at": 10.0}, {"sid": "s11", "ended_at": 11.0},
        {"sid": "s12", "ended_at": 12.0}, {"sid": "s13", "ended_at": 13.0},
        {"sid": "s14", "ended_at": 14.0}, {"sid": "s15", "ended_at": 15.0},
        {"sid": "s16", "ended_at": 16.0}, {"sid": "s17", "ended_at": 17.0},
        {"sid": "s18", "ended_at": 18.0}, {"sid": "s19", "ended_at": 19.0},
    ]}, "next", [
        {"sid": "s01", "ended_at": 1.0}, {"sid": "s02", "ended_at": 2.0},
        {"sid": "s03", "ended_at": 3.0}, {"sid": "s04", "ended_at": 4.0},
        {"sid": "s05", "ended_at": 5.0}, {"sid": "s06", "ended_at": 6.0},
        {"sid": "s07", "ended_at": 7.0}, {"sid": "s08", "ended_at": 8.0},
        {"sid": "s09", "ended_at": 9.0}, {"sid": "s10", "ended_at": 10.0},
        {"sid": "s11", "ended_at": 11.0}, {"sid": "s12", "ended_at": 12.0},
        {"sid": "s13", "ended_at": 13.0}, {"sid": "s14", "ended_at": 14.0},
        {"sid": "s15", "ended_at": 15.0}, {"sid": "s16", "ended_at": 16.0},
        {"sid": "s17", "ended_at": 17.0}, {"sid": "s18", "ended_at": 18.0},
        {"sid": "s19", "ended_at": 19.0}, {"sid": "current", "ended_at": 42.0},
    ], id="newest-twenty"),
])
def test_earlier_sids(rec, sid, expected):
    from dan.transcripts.earlier_sids import earlier_sids

    original = copy.deepcopy(rec)
    assert earlier_sids(rec, sid, 42.0) == expected
    assert rec == original
