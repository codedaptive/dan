# codechi:test zut
"""D476 (Orc-Tessera #4325): drop_slow marks an open slow-tests follow-up dropped, with its reason, time and dropper,
and answers None for an id that is not open. Pure: a list in, a list out."""

from dan.review.findings import drop_slow


def entry(ident, state="open", zone="cli"):
    return {"id": ident, "zone": zone, "state": state, "closed": None, "closed_by": None}


def test_drop_slow():
    rows = [
        ("open", [entry("slow#1"), entry("slow#2", zone="forge")], "slow#1", "measured lock waits", "Orc-Tessera",
         [{"id": "slow#1", "zone": "cli", "state": "dropped", "closed": "NOW", "closed_by": None,
           "reason": "measured lock waits", "dropped_by": "Orc-Tessera"}, entry("slow#2", zone="forge")]),
        ("unknown", [entry("slow#1")], "slow#9", "r", "S", None),
        ("closed", [entry("slow#1", state="closed")], "slow#1", "r", "S", None),
        ("dropped", [entry("slow#1", state="dropped")], "slow#1", "r", "S", None),
        ("empty", [], "slow#1", "r", "S", None),
    ]
    for case, items, ident, reason, dropper, expected in rows:
        assert drop_slow(items, ident, reason, dropper, "NOW") == expected, case
