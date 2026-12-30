import json
from types import SimpleNamespace

import pytest

from dan.landing.findings.counts import finding_counts
from dan.landing.findings.listing import filtered_findings
from dan.program.landing import landing_ports
from dan.testing.landing_findings_standin import LandingFindingsStandin


@pytest.fixture(params=["local", "standin"])
def findings_store(request, tmp_path):
    team = SimpleNamespace(dir=tmp_path)
    damaged = set()
    if request.param == "local":
        ports = landing_ports(tmp_path)
        store = ports.findings_store
        assert ports.findings_store is store
    else:
        store = LandingFindingsStandin(damaged=damaged, filter_rows=filtered_findings, count_rows=finding_counts)
    return store, team, damaged, request.param


@pytest.mark.parametrize(
    "batches, expected",
    [
        ([[]], [[]]),
        ([["first", "second"], ["third"]], [
            [{"id": "alpha#1", "what": "first"}, {"id": "alpha#2", "what": "second"}],
            [{"id": "alpha#3", "what": "third"}],
        ]),
        ([["first"], [], ["second"]], [
            [{"id": "alpha#1", "what": "first"}], [], [{"id": "alpha#2", "what": "second"}],
        ]),
    ],
    ids=["empty", "append-multiple", "empty-between-appends"],
)
def test_file(findings_store, batches, expected):
    store, team, _, _ = findings_store
    for batch, new_rows in zip(batches, expected):
        def build(saved):
            return [{"id": f"alpha#{len(saved) + index}", "what": what}
                    for index, what in enumerate(batch, 1)]

        assert store.file(team, "alpha", build) == new_rows
    assert store.get(team, "alpha") == [row for rows in expected for row in rows]


@pytest.mark.parametrize(
    "key, filters, expected",
    [
        (None, {}, [
            {"id": "alpha#1", "state": "open", "zone": "one"},
            {"id": "alpha#2", "state": "closed", "zone": "two"},
            {"id": "beta#1", "state": "open", "zone": "two"},
        ]),
        ("alpha", {}, [
            {"id": "alpha#1", "state": "open", "zone": "one"},
            {"id": "alpha#2", "state": "closed", "zone": "two"},
        ]),
        ("missing", {}, []),
        (None, {"open_only": True}, [
            {"id": "alpha#1", "state": "open", "zone": "one"},
            {"id": "beta#1", "state": "open", "zone": "two"},
        ]),
        (None, {"zone": "two"}, [
            {"id": "alpha#2", "state": "closed", "zone": "two"},
            {"id": "beta#1", "state": "open", "zone": "two"},
        ]),
        (None, {"open_only": True, "zone": "two"}, [
            {"id": "beta#1", "state": "open", "zone": "two"},
        ]),
        ("alpha", {"open_only": True, "zone": "two"}, []),
    ],
    ids=["all", "key", "missing", "open", "zone", "open-zone", "key-open-zone"],
)
def test_get(findings_store, key, filters, expected):
    store, team, _, _ = findings_store
    store.file(team, "beta", lambda saved: [{"id": "beta#1", "state": "open", "zone": "two"}])
    store.file(team, "alpha", lambda saved: [
        {"id": "alpha#1", "state": "open", "zone": "one"},
        {"id": "alpha#2", "state": "closed", "zone": "two"},
    ])
    assert store.get(team, key, **filters) == expected


@pytest.mark.parametrize("key", [None, "broken"], ids=["all-skips", "key-raises"])
def test_get_damaged(findings_store, key):
    store, team, damaged, implementation = findings_store
    store.file(team, "alpha", lambda saved: [{"id": "alpha#1", "state": "open", "zone": "one"}])
    if implementation == "local":
        (team.dir / "findings" / "broken.json").write_text("{invalid", encoding="utf-8")
    else:
        store.file(team, "broken", lambda saved: [{"id": "broken#1", "state": "open", "zone": "one"}])
        damaged.add((team.dir, "broken"))
    if key is None:
        assert store.get(team) == [{"id": "alpha#1", "state": "open", "zone": "one"}]
    else:
        with pytest.raises(json.JSONDecodeError):
            store.get(team, key)


@pytest.mark.parametrize(
    "rows, sent_back, receipts, g2, expected",
    [
        ([], [], False, (), {
            "total": 0, "findings": 0, "sent_back": 0, "g2": 0, "kind": {}, "reason": {}, "by": {},
        }),
        ([
            {"id": "alpha#1", "by": "A", "receipt": "none"},
            {"id": "alpha#2", "by": "A", "kind": None, "receipt": "abc"},
            {"id": "alpha#3", "by": "A", "kind": 9},
            {"id": "alpha#4", "by": "A", "kind": "future"},
        ], [{"findings": [{"kind": "security", "what": "Reason: Wire"}]}], True,
         ({"findings": [{"reason": "gate"}]},), {
             "total": 6, "findings": 4, "sent_back": 1, "g2": 1,
             "kind": {"(none)": 3, "future": 1, "security": 1},
             "reason": {"(none)": 4, "Wire": 1, "gate": 1},
             "by": {"A": 4, "Kong": 1}, "receipt": {"(not given)": 2, "none": 1, "id": 1},
         }),
    ],
    ids=["empty", "kinds-sent-back-g2-receipts"],
)
def test_tally(findings_store, rows, sent_back, receipts, g2, expected):
    store, team, _, _ = findings_store
    store.file(team, "alpha", lambda saved: rows)
    assert store.tally(store.get(team, "alpha"), sent_back, receipts, g2=g2) == expected
