"""Naming, ending and looking up landing sets."""
import importlib
import json
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_ccwuji_sets")
MEMBERS = [{"zone": "A", "wo": "wo1"}, {"zone": "B", "wo": "wo2"}]


@pytest.fixture
def team(tmp_path):
    (tmp_path / "land").mkdir()
    team = setup.FakeTeam(cl, tmp_path / "land")
    team.root = tmp_path
    team.repo = tmp_path
    team.integration = "integration"
    team.v55 = True
    team.zones = {"A": ["a"], "B": ["b"]}
    team.m = {}
    team.c = lambda key, default: default
    return team


GONE = {"wo": "wo1", "zone": "A", "workspace": "rwt-wo1", "tree": "/nowhere/wo1", "partners": ["B/wo2"]}


@pytest.mark.parametrize("members,end,existing,live,code", [
    (["A:wo1", "B:wo2"], False, {}, None, None),
    (["A:wo1"], False, {}, None, 2),
    (["A:wo1", "A:wo2"], False, {}, None, 2),
    (["A:wo1", "C:wo2"], False, {}, None, 2),
    (["A:wo1", "B:wo2"], False, {"other": {"members": MEMBERS}}, None, 2),
    ([], True, {"bundle": {"members": MEMBERS}}, None, None),
    ([], True, {"bundle": {"members": MEMBERS}}, GONE, None),
    ([], True, {}, None, 2),
    (["A:wo1"], True, {"bundle": {"members": MEMBERS}}, None, 2),
], ids=["name", "too-few", "duplicate-zone", "unknown-zone", "zone-held", "end", "end-folder-gone", "end-unknown",
        "end-members"])
def test_cmd_set(team, capsys, monkeypatch, members, end, existing, live, code):
    monkeypatch.setattr(cl.codeteam_jj, "squash_recorded",
                        lambda repo, zone: "squash-a" if zone == "zone/A" else None)
    path = team.dir / cl.SETS_FILE
    original = json.dumps(existing)
    path.write_text(original)
    if live:
        team.save_wo(dict(live))
    try:
        cl.cmd_set(team, SimpleNamespace(name="bundle", end=end, members=members))
        exit_code = None
    except SystemExit as exc:
        exit_code = exc.code
    output = capsys.readouterr()
    assert exit_code == code
    if code == 2:
        assert path.read_text() == original
    elif end:
        assert output.out.strip().splitlines()[-1] == "set bundle: ended"
        assert "bundle" not in json.loads(path.read_text())
        if live:
            assert "partners" not in json.loads(team.wo_file("wo1").read_text())
    else:
        assert output.out.strip() == "set bundle: A:wo1 B:wo2"
        record = json.loads(path.read_text())["bundle"]
        assert record["members"] == MEMBERS
        assert record["named"]
        assert record["squashed"] == {"A": "squash-a"}
        assert record["g4"] == {}


@pytest.mark.parametrize("zone,expected", [
    ("A", {"members": MEMBERS, "name": "bundle", "partners": ["B"]}),
    ("C", None),
], ids=["held", "free"])
def test_zone_set(team, zone, expected):
    (team.dir / cl.SETS_FILE).write_text(json.dumps({"bundle": {"members": MEMBERS}}))
    try:
        result = cl.zone_set(team, zone)
    except SystemExit as exc:
        result = f"exit {exc.code}"
    assert result == expected


@pytest.mark.parametrize("record,expected", [
    (None, []),
    ({"wo": "wo1", "zone": "A", "tree": "/nowhere/wo1", "partners": ["B/wo2"]}, ["B/wo2"]),
    ({"wo": "wo1", "zone": "A", "tree": "/nowhere/wo1"}, []),
], ids=["no-record", "folder-gone", "no-partners"])
def test_request_partners(team, record, expected):
    if record:
        team.save_wo(record)
    assert cl.request_partners(team, "A", "wo1") == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
