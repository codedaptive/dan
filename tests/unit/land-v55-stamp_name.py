#!/opt/homebrew/bin/python3 -u
"""Promotion stamp names are stable, unique, and do not expose commit IDs."""
import datetime
import hashlib
import importlib.machinery
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("stamp_test_setup", str(ROOT / "tests/unit/land-v54.py"))
spec = importlib.util.spec_from_loader(loader.name, loader)
setup = importlib.util.module_from_spec(spec)
loader.exec_module(setup)
cl = setup.cl
H1 = "abcdef0123456789abcdef0123456789abcdef01"
H2 = "1234567890abcdef1234567890abcdef12345678"


def date_on(day):
    return SimpleNamespace(date=SimpleNamespace(today=Mock(return_value=datetime.date.fromisoformat(day))))


def test_first_and_second_names_on_same_day():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        with patch.object(cl, "dt", date_on("2026-11-20")):
            assert cl.stamp_name(team, H1, new=True) == "docs-stamp-2026-11-20-1"
            assert cl.stamp_name(team, H2, new=True) == "docs-stamp-2026-11-20-2"
        assert json.loads((team.dir / "docs-stamp-names.json").read_text()) == {
            H1: "docs-stamp-2026-11-20-1", H2: "docs-stamp-2026-11-20-2"}


def test_retry_and_lookup_remain_stable_on_later_day():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        with patch.object(cl, "dt", date_on("2026-11-20")):
            cl.stamp_name(team, H1, new=True)
        with patch.object(cl, "dt", date_on("2026-11-21")):
            assert cl.stamp_name(team, H1, new=True) == "docs-stamp-2026-11-20-1"
            assert cl.stamp_name(team, H1) == "docs-stamp-2026-11-20-1"


def test_unknown_lookup_does_not_create_map():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        assert cl.stamp_name(team, H1) is None
        assert not (team.dir / "docs-stamp-names.json").exists()


def test_retired_record_reserves_number():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        (team.dir / "wo" / "docs-stamp-2026-11-20-1.retired.json").write_text("{}")
        with patch.object(cl, "dt", date_on("2026-11-20")):
            assert cl.stamp_name(team, H1, new=True) == "docs-stamp-2026-11-20-2"


def test_existing_map_value_reserves_number():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        (team.dir / "docs-stamp-names.json").write_text(json.dumps({H2: "docs-stamp-2026-11-20-1"}))
        with patch.object(cl, "dt", date_on("2026-11-20")):
            assert cl.stamp_name(team, H1, new=True) == "docs-stamp-2026-11-20-2"


def test_record_number_matching_is_exact():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        (team.dir / "wo" / "docs-stamp-2026-11-20-10.json").write_text("{}")
        with patch.object(cl, "dt", date_on("2026-11-20")):
            assert cl.stamp_name(team, H1, new=True) == "docs-stamp-2026-11-20-1"


def test_legacy_landed_name_is_reused_in_both_modes():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        (team.dir / "wo" / "docs-stamp-abcdef0123.landed.json").write_text("{}")
        assert cl.stamp_name(team, H1) == "docs-stamp-abcdef0123"
        assert cl.stamp_name(team, H1, new=True) == "docs-stamp-abcdef0123"
        assert not (team.dir / "docs-stamp-names.json").exists()


def test_many_names_are_distinct_and_hex_free():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        hashes = [hashlib.sha1(str(i).encode()).hexdigest() for i in range(50)]
        with patch.object(cl, "dt", date_on("2026-11-20")):
            names = [cl.stamp_name(team, h, new=True) for h in hashes]
        assert len(set(names)) == 50
        assert all(not re.search(r"[0-9a-f]{7,}", name) and h[:7] not in name
                   for h, name in zip(hashes, names))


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
