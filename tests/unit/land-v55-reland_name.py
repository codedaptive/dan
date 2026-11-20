#!/opt/homebrew/bin/python3 -u
"""Migrate's reland names count up per zone, hold no commit id, and skip an orig a record already brings back."""
import importlib.machinery
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("reland_test_setup", str(ROOT / "tests/unit/land-v54.py"))
spec = importlib.util.spec_from_loader(loader.name, loader)
setup = importlib.util.module_from_spec(spec)
loader.exec_module(setup)
cl = setup.cl
ORIG = "0123456789abcdef0123456789abcdef01234567"
OTHER = "fedcba9876543210fedcba9876543210fedcba98"


def team_with(records):
    tmp = tempfile.TemporaryDirectory()
    team = setup.team_at(Path(tmp.name))
    wo = team.dir / "wo"
    wo.mkdir(parents=True, exist_ok=True)
    for name, rec in records.items():
        (wo / name).write_text(json.dumps(rec))
    return tmp, team


def test_first_name_in_a_zone_is_one_and_holds_no_commit_id():
    tmp, team = team_with({})
    with tmp:
        name = cl.reland_name(team, "a", ORIG)
        assert name == "v2-reland-a-1"
        assert not re.search(r"[0-9a-f]{7,}", name)


def test_numbers_used_by_open_landed_or_retired_records_are_skipped():
    tmp, team = team_with({"v2-reland-a-1.json": {"reland_of": OTHER}, "v2-reland-a-2.retired.json": {},
                           "v2-reland-a-3.landed.json": {"reland_of": "x"}, "v2-reland-b-4.json": {}})
    with tmp:
        assert cl.reland_name(team, "a", ORIG) == "v2-reland-a-4"
        assert cl.reland_name(team, "b", ORIG) == "v2-reland-b-1"


def test_open_or_landed_record_holding_orig_returns_none():
    for end in (".json", ".landed.json"):
        tmp, team = team_with({f"v2-reland-a-1{end}": {"reland_of": ORIG}})
        with tmp:
            assert cl.reland_name(team, "a", ORIG) is None


def test_retired_record_holding_orig_does_not_hold_it():
    tmp, team = team_with({"v2-reland-a-1.retired.json": {"reland_of": ORIG}})
    with tmp:
        assert cl.reland_name(team, "a", ORIG) == "v2-reland-a-2"


def test_old_format_record_holds_orig():
    for end in (".json", ".landed.json"):
        tmp, team = team_with({f"v2-reland-a-01234567{end}": {}})
        with tmp:
            assert cl.reland_name(team, "a", ORIG) is None


if __name__ == "__main__":
    failed = 0
    for name, test in list(globals().items()):
        if name.startswith("test_") and callable(test):
            try:
                test()
                print(f"PASS {name}")
            except Exception as exc:
                failed += 1
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{failed} failed" if failed else "all passed")
    sys.exit(bool(failed))
