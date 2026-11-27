"""Zone ZIT: a real jj and Git publish's PUBLISHED_FILE row lists the work orders its squash's commits name."""

import json
from pathlib import Path
from runpy import run_path
import sys

import pytest


ROOT = Path(__file__).resolve().parents[3]
_REAL = run_path(str(ROOT / "tests" / "integration" / "test_land_v55_real.py"))
sandbox, repository_seed, pytestmark = (
    _REAL["sandbox"], _REAL["repository_seed"], _REAL["pytestmark"]
)


@pytest.mark.parametrize(
    "descriptions, expected",
    [
        (["first\n\nRequest: wo-b", "second\n\nRequest: wo-a", "third\n\nRequest: wo-b"],
         ["wo-a", "wo-b"]),
        (["ordinary work"], []),
    ],
    ids=["sorted-unique", "no-request"],
)
def test_published_row_lists_squashed_work_orders(sandbox, descriptions, expected):
    box = sandbox
    tree = box.cut("joined-work")
    for number, description in enumerate(descriptions):
        (tree / "app/a.txt").write_text(f"work {number}\n")
        box.jj("commit", "-m", description, cwd=tree)
    box.land("join", "joined-work")
    _, change, commit = box.land("squash", "app", "-m", "combined work").stdout.split()
    box.land("approve", change, commit)
    box.land("land-change", change)
    box.land("land-verdict", change, "pass")
    rows = [json.loads(line) for line in (box.land_dir / "v55-published.jsonl").read_text().splitlines()]
    row = next(row for row in rows if row["change_id"] == change)
    assert row.get("wos") == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
