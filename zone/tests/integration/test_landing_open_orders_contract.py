import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.adapters.files import LocalFiles
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles


@pytest.fixture(params=["local", "memory"])
def orders_case(request, tmp_path):
    if request.param == "local":
        from dan.landing.shared.open_orders_local import LocalOpenOrders

        files = LocalFiles()
        implementation = LocalOpenOrders
        team = SimpleNamespace(dir=tmp_path / "land")
    else:
        from dan.testing.landing_open_orders import MemoryOpenOrders

        files = FakeFiles(clock=FakeClock())
        implementation = MemoryOpenOrders
        team = SimpleNamespace(dir=Path("/team/land"))
    files.ensure_folder(team.dir / "wo")
    return implementation(SimpleNamespace(files=files)), files, team


@pytest.mark.parametrize(
    ("files_data", "expected"),
    [
        pytest.param({}, [], id="empty"),
        pytest.param(
            {
                "z.json": '{"wo":"z","zone":"beta","held":{"reason":"review"}}',
                "a.json": '{"wo":"a","zone":"alpha","joined":true,"partners":["z"]}',
                "m.json": '{"wo":"m","zone":"middle"}',
                "bad.json": '{"wo":',
                "closed.landed.json": '{"wo":"closed","landed_commit":"abc"}',
                "gone.retired.json": '{"wo":"gone","outcome":"retired"}',
            },
            [
                ("a.json", {"wo": "a", "zone": "alpha", "joined": True, "partners": ["z"]}),
                ("m.json", {"wo": "m", "zone": "middle"}),
                ("z.json", {"wo": "z", "zone": "beta", "held": {"reason": "review"}}),
            ],
            id="sorted-live-skips-malformed-and-closed",
        ),
    ],
)
def test_open_records(orders_case, files_data, expected):
    orders, files, team = orders_case
    for name, text in files_data.items():
        files.write_text(team.dir / "wo" / name, text)
    assert orders.open_records(team) == [(team.dir / "wo" / name, record) for name, record in expected]


@pytest.mark.parametrize(
    ("filename", "content", "expected"),
    [
        pytest.param("work.json", {"zone": "core", "wo": "work", "joined": True, "held": "review"},
                     {"zone": "core", "wo": "work", "joined": True, "held": "review"}, id="joined-live"),
        pytest.param("work.json", {"zone": "core", "wo": "work", "joined": False}, None, id="unjoined-live"),
        pytest.param("work.landed.json", {"zone": "core", "wo": "work", "joined": True, "tip": "abc"},
                     {"zone": "core", "wo": "work", "joined": True, "tip": "abc"}, id="joined-landed"),
        pytest.param("work.retired.json", {"zone": "core", "wo": "work", "joined": True, "outcome": "retired"},
                     {"zone": "core", "wo": "work", "joined": True, "outcome": "retired"}, id="joined-retired"),
    ],
)
def test_request_record(orders_case, filename, content, expected):
    orders, files, team = orders_case
    path = team.dir / "wo" / filename
    files.write_text(path, json.dumps(content))
    assert orders.request_record(team.dir / "wo", "core", "work") == ((path, expected) if expected else None)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        pytest.param("shipped", {"wo": "shipped", "tip": "abc", "landed_commit": "def", "set": ["shipped", "other"]},
                     id="landed"),
        pytest.param("withdrawn", None, id="retired-is-not-landed"),
        pytest.param("missing", None, id="absent"),
    ],
)
def test_landed_record(orders_case, name, expected):
    orders, files, team = orders_case
    files.write_text(team.dir / "wo" / "shipped.landed.json",
                     '{"wo":"shipped","tip":"abc","landed_commit":"def","set":["shipped","other"]}')
    files.write_text(team.dir / "wo" / "withdrawn.retired.json",
                     '{"wo":"withdrawn","outcome":"retired","reason":"closed"}')
    assert orders.landed_record(team, name) == expected


@pytest.mark.parametrize("present", [False, True], ids=["absent", "partners-and-outcomes"])
def test_sets(orders_case, present):
    orders, files, team = orders_case
    if present:
        files.write_text(team.dir / "v55-sets.json", json.dumps({
            "bundle": {"named": "n1", "members": [
                {"zone": "core", "wo": "one", "outcome": "kept", "reason": "held"},
                {"zone": "ui", "wo": "two", "outcome": "released"},
            ]},
        }))
    assert orders.sets(team) == ({
        "bundle": {"named": "n1", "members": [
            {"zone": "core", "wo": "one", "outcome": "kept", "reason": "held"},
            {"zone": "ui", "wo": "two", "outcome": "released"},
        ]},
    } if present else {})


@pytest.fixture
def scan_case(orders_case):
    orders, files, team = orders_case
    for name, text in {
        "z.json": '{"wo":"z","joined":true}',
        "a.json": '{"wo":"a","held":"review"}',
        "broken.json": '{"wo":',
        "b.landed.json": '{"wo":"b","tip":"abc"}',
        "c.retired.json": '{"wo":"c","outcome":"retired"}',
        "bad.retired.json": '{"wo":',
    }.items():
        files.write_text(team.dir / "wo" / name, text)
    return orders, files, team


def test_readable_open_records(scan_case):
    orders, _, team = scan_case
    assert list(orders.readable_open_records(team)) == [
        {"wo": "a", "held": "review"}, {"wo": "z", "joined": True},
    ]


def test_record_files(scan_case):
    orders, _, team = scan_case
    assert set(orders.record_files(team)) == {
        team.dir / "wo" / name for name in (
            "a.json", "z.json", "broken.json", "b.landed.json", "c.retired.json", "bad.retired.json",
        )
    }


@pytest.mark.parametrize(
    ("name", "expected"),
    [("a.json", {"wo": "a", "held": "review"}), ("broken.json", None), ("missing.json", None)],
    ids=["readable", "malformed", "absent"],
)
def test_record_at(scan_case, name, expected):
    orders, _, team = scan_case
    assert orders.record_at(team.dir / "wo" / name) == expected


def test_records_live_first(scan_case):
    orders, _, team = scan_case
    records = list(orders.records_live_first(team))
    assert len(records) == 4
    assert {record["wo"]: record for record in records[:2]} == {
        "a": {"wo": "a", "held": "review"}, "z": {"wo": "z", "joined": True},
    }
    assert {record["wo"]: record for record in records[2:]} == {
        "b": {"wo": "b", "tip": "abc"}, "c": {"wo": "c", "outcome": "retired"},
    }


def test_retired_records(scan_case):
    orders, _, team = scan_case
    assert list(orders.retired_records(team)) == [{"wo": "c", "outcome": "retired"}]


@pytest.mark.parametrize(("name", "expected"), [("a", True), ("b", False), ("c", False), ("missing", False)])
def test_is_open(scan_case, name, expected):
    orders, _, team = scan_case
    assert orders.is_open(team, name) is expected


@pytest.mark.parametrize(("name", "expected"), [("a", False), ("b", True), ("c", False), ("missing", False)])
def test_is_landed(scan_case, name, expected):
    orders, _, team = scan_case
    assert orders.is_landed(team, name) is expected


@pytest.mark.parametrize(("name", "expected"), [("a", False), ("b", False), ("c", True), ("missing", False)])
def test_is_retired(scan_case, name, expected):
    orders, _, team = scan_case
    assert orders.is_retired(team, name) is expected


def test_read_open(scan_case):
    orders, _, team = scan_case
    assert orders.read_open(team, "a") == {"wo": "a", "held": "review"}


def test_read_retired(scan_case):
    orders, _, team = scan_case
    assert orders.read_retired(team, "c") == {"wo": "c", "outcome": "retired"}


@pytest.mark.parametrize(
    ("besides", "expected"),
    [("docs-stamp-b", "docs-stamp-c"), ("docs-stamp-c", "docs-stamp-b")],
    ids=["exclude-first", "select-first"],
)
def test_open_stamp(orders_case, besides, expected):
    orders, files, team = orders_case
    for name in ("docs-stamp-d.json", "docs-stamp-c.json", "docs-stamp-b.json", "docs-stamp-a.json",
                 "docs-stamp-a.landed.json", "docs-stamp-d.retired.json"):
        files.write_text(team.dir / "wo" / name, "{}")
    assert orders.open_stamp(team, besides) == expected


def test_landed_stamp_records(orders_case):
    orders, files, team = orders_case
    for name, text in {
        "docs-stamp-a.landed.json": '{"wo":"docs-stamp-a","tip":"abc"}',
        "docs-stamp-b.landed.json": '{"wo":',
        "docs-stamp-c.json": '{"wo":"docs-stamp-c"}',
    }.items():
        files.write_text(team.dir / "wo" / name, text)
    assert list(orders.landed_stamp_records(team)) == [("docs-stamp-a", {"wo": "docs-stamp-a", "tip": "abc"})]


@pytest.mark.parametrize(
    ("filename", "record", "expected"),
    [
        ("v2-reland-core-12345678.json", {}, True),
        ("v2-reland-core-other.landed.json", {"reland_of": "1234567890"}, True),
        ("v2-reland-core-12345678.retired.json", {"reland_of": "1234567890"}, False),
        ("v2-reland-core-other.json", {"reland_of": "different"}, False),
    ],
    ids=["name", "landed-origin", "retired", "different"],
)
def test_is_relanded(orders_case, filename, record, expected):
    orders, files, team = orders_case
    files.write_text(team.dir / "wo" / filename, json.dumps(record))
    assert orders.is_relanded(team, "core", "1234567890") is expected


@pytest.mark.parametrize("present", [False, True], ids=["absent", "present"])
def test_present_sets(orders_case, present):
    orders, files, team = orders_case
    if present:
        files.write_text(team.dir / "v55-sets.json", '{"set-a":{"members":[{"zone":"core","wo":"a"}]}}')
    assert orders.present_sets(team) == ({"set-a": {"members": [{"zone": "core", "wo": "a"}]}} if present else {})


@pytest.mark.parametrize("present", [False, True], ids=["absent", "present"])
def test_set_names(orders_case, present):
    orders, files, team = orders_case
    if present:
        files.write_text(team.dir / "v55-sets.json", '{"set-b":{"members":[]},"set-a":{"members":[]}}')
    assert orders.set_names(team) == (["set-b", "set-a"] if present else [])


@pytest.mark.parametrize("present", [False, True], ids=["absent", "retired"])
def test_retired_set(orders_case, present):
    orders, files, team = orders_case
    files.ensure_folder(team.dir / "sets")
    if present:
        files.write_text(team.dir / "sets" / "bundle.retired.json",
                         '{"named":"n1","members":[{"zone":"core","wo":"a","outcome":"kept"}]}')
    assert orders.retired_set(team, "bundle") == (
        {"named": "n1", "members": [{"zone": "core", "wo": "a", "outcome": "kept"}]} if present else None
    )
