#!/opt/homebrew/bin/python3 -u
"""Migrate's reland names count up per zone, hold no commit id, and skip an orig a record already brings back."""
import importlib.machinery
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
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


@pytest.mark.parametrize("records,zone,want,check_no_hash", [
    ({}, "a", "v2-reland-a-1", True),
    ({"v2-reland-a-1.json": {"reland_of": OTHER}, "v2-reland-a-2.retired.json": {},
      "v2-reland-a-3.landed.json": {"reland_of": "x"}, "v2-reland-b-4.json": {}}, "a", "v2-reland-a-4", False),
    ({"v2-reland-a-1.json": {"reland_of": OTHER}, "v2-reland-a-2.retired.json": {},
      "v2-reland-a-3.landed.json": {"reland_of": "x"}, "v2-reland-b-4.json": {}}, "b", "v2-reland-b-1", False),
    ({"v2-reland-a-1.json": {"reland_of": ORIG}}, "a", None, False),
    ({"v2-reland-a-1.landed.json": {"reland_of": ORIG}}, "a", None, False),
    ({"v2-reland-a-1.retired.json": {"reland_of": ORIG}}, "a", "v2-reland-a-2", False),
    ({"v2-reland-a-01234567.json": {}}, "a", None, False),
    ({"v2-reland-a-01234567.landed.json": {}}, "a", None, False),
], ids=["first", "used-a", "used-b", "open", "landed", "retired", "old-open", "old-landed"])
def test_reland_name(records, zone, want, check_no_hash):
    tmp, team = team_with(records)
    with tmp:
        name = cl.reland_name(team, zone, ORIG)
        assert name == want
        if check_no_hash:
            assert not re.search(r"[0-9a-f]{7,}", name)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
