# codechi:test rit
"""Unit tests for stalled-wait detection (dan.policy.stalled_waits); its patrol adapter's are in
test_patrol_stalled_waits.py and test_patrol_stalled_waits_inputs.py."""
import pytest
from dan.model.patrol import WAKES
from dan.policy.stalled_waits import stalled_waits

NOW = 1_000_000.0
RECORDS = [
    {"wo": "A", "zone": "z", "tree": "/trees/A"},
    {"wo": "B", "zone": "z", "tree": "/trees/B"},
]


@pytest.mark.parametrize(
    "wait, quiet, reported, waiter, complete",
    [
        pytest.param("waits for B", (False, NOW - 5 * 3600), True, True, True,
                     id="stalled_target"),
        pytest.param("waits for B", (False, NOW - 30 * 60), False, False, False,
                     id="recent"),
        pytest.param("waits for B", None, False, False, False, id="unjudgeable"),
        pytest.param("waits for B.", (False, NOW - 5 * 3600), True, True, False,
                     id="trailing_period"),
        pytest.param("waits for B", (False, NOW - 3 * 3600 - 59 * 60),
                     False, False, False, id="three_hours_fifty_nine"),
        pytest.param("waits for B", (True, NOW - 5 * 3600), False, False, False,
                     id="live_target"),
        pytest.param("waits for B", (False, NOW - 4 * 3600), True, True, False,
                     id="four_hours"),
        pytest.param("Waits-B", (False, NOW - 5 * 3600), True, True, False,
                     id="capitalized"),
        *[pytest.param(f"{prefix}-B", (False, NOW - 5 * 3600), True, True, False,
                       id=f"prefix_{prefix}")
          for prefix in ("blocked", "waiting", "held", "handed", "accepted", "for")],
    ],
)
def test_stalled_named_waits(wait, quiet, reported, waiter, complete):
    lines = stalled_waits(RECORDS, {"A": wait}, lambda rec: quiet, NOW)
    if not reported:
        assert lines == []
        return
    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    if waiter:
        assert "A wait for it" in lines[0]
    if complete:
        assert "STALLED WAIT on A" not in lines[0]
        assert any(w in lines[0] for w in WAKES)
        assert lines[0].endswith("Give it a lead, or tell the work waiting on it why it waits.")


@pytest.mark.parametrize("names, waiter, excluded", [
    pytest.param(("A", "PK-helper"), True, (), id="hyphenated_target"),
    pytest.param(("A", "PK-helper", "helper", "promote"), False, ("helper", "promote"),
                 id="suffix_parts"),
])
def test_stalled_hyphenated_wait(names, waiter, excluded):
    records = [{"wo": name, "zone": "z", "tree": f"/trees/{name}"} for name in names]
    lines = stalled_waits(records, {"A": "waits-PK-helper-promote"},
                          lambda rec: (False, NOW - 5 * 3600), NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on PK-helper:")
    if waiter:
        assert "A wait for it" in lines[0]
    for name in excluded:
        assert f"STALLED WAIT on {name}:" not in lines[0]


def test_held_reason_does_not_split_unprefixed_hyphenated_token():
    records = [
        {"wo": "A", "zone": "z", "tree": "/trees/A",
         "held": {"because": "waits for the Rust-half set", "at": "2026-01-01T00:00:00+00:00"}},
        {"wo": "Rust", "zone": "z", "tree": "/trees/Rust"},
        {"wo": "half", "zone": "z", "tree": "/trees/half"},
    ]
    lines = stalled_waits(records, {}, lambda rec: (False, NOW - 5 * 3600), NOW)

    assert lines == []


def test_held_record_reason_reports_the_target_it_names():
    records = [
        {"wo": "X", "zone": "z", "tree": "/trees/X",
         "held": {"because": "waits for B", "at": "2026-01-01T00:00:00+00:00"}},
        {"wo": "B", "zone": "z", "tree": "/trees/B"},
    ]
    lines = stalled_waits(records, {}, lambda rec: (False, NOW - 5 * 3600), NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    assert "X wait for it" in lines[0]


@pytest.mark.parametrize("target", [
    {"wo": "B", "zone": "z", "tree": "/trees/B", "held": {"because": "on hold", "at": "2026-01-01"}},
    {"wo": "B", "zone": "z", "tree": "/trees/B", "queued": True},
], ids=["held", "queued"])
def test_evidence_named_target_waiting_itself_is_not_stalled(target):
    lines = stalled_waits([RECORDS[0], target], {"A": "waits for B"},
                          lambda rec: (False, NOW - 5 * 3600), NOW)

    assert lines == []


def test_evidence_ledger_waiter_is_not_named_as_stalled_target():
    lines = stalled_waits(RECORDS, {"A": "waits for B"},
                          lambda rec: (False, NOW - 5 * 3600), NOW, staged=frozenset({"B"}))

    assert lines == []


@pytest.mark.parametrize("name,zone", [
    ("B", "orc"),
    ("docs-x", "z"),
    ("revert-x", "z"),
], ids=["orchestrator", "docs", "revert"])
def test_evidence_skipped_named_target_is_not_reported(name, zone):
    target = {"wo": name, "zone": zone, "tree": "/trees/target"}
    lines = stalled_waits([RECORDS[0], target], {"A": f"waits for {name}"},
                          lambda rec: (False, NOW - 5 * 3600), NOW)

    assert lines == []


def test_sweep_held_record_without_reason_preserves_other_wait():
    records = RECORDS + [{"wo": "X", "zone": "z", "tree": "/trees/X", "held": {"at": "x"}}]
    lines = stalled_waits(records, {"A": "waits for B"},
                          lambda rec: (False, NOW - 5 * 3600), NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    assert "A wait for it" in lines[0]
