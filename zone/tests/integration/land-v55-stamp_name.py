#!/opt/homebrew/bin/python3 -u
"""Promotion stamp names are stable, unique, and do not expose commit IDs."""
import datetime
import hashlib
import importlib
import json
import re
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[3]
setup = importlib.import_module("land-v55-setup").load_entry("stamp_test_setup", ROOT / "tests/unit/land-v54.py", run=None)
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


def test_taken_numbers_are_reserved_and_matched_exactly():
    cases = [
        ("retired_record", {"docs-stamp-2026-11-20-1.retired.json": "{}"}, None, "docs-stamp-2026-11-20-2"),
        ("existing_map_value", {}, {H2: "docs-stamp-2026-11-20-1"}, "docs-stamp-2026-11-20-2"),
        ("record_number_exact", {"docs-stamp-2026-11-20-10.json": "{}"}, None, "docs-stamp-2026-11-20-1"),
    ]
    failed = []
    for row_id, records, names, expected in cases:
        with tempfile.TemporaryDirectory() as tmp:
            team = setup.team_at(Path(tmp))
            for name, text in records.items():
                (team.dir / "wo" / name).write_text(text)
            if names is not None:
                (team.dir / "docs-stamp-names.json").write_text(json.dumps(names))
            with patch.object(cl, "dt", date_on("2026-11-20")):
                actual = cl.stamp_name(team, H1, new=True)
        print(f"{'PASS' if actual == expected else 'FAIL'} {row_id}: {actual}")
        if actual != expected:
            failed.append(row_id)
    assert not failed, f"failed rows: {', '.join(failed)}"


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
