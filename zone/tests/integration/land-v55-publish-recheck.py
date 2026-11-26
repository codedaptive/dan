"""A G8 verdict must recheck approval before publishing real jj landings."""

import json
from pathlib import Path
from runpy import run_path
import sys

import pytest


ROOT = Path(__file__).resolve().parents[3]
_REAL = run_path(str(ROOT / "tests/integration/test_land_v55_real.py"))
sandbox, repository_seed, pytestmark = (
    _REAL["sandbox"], _REAL["repository_seed"], _REAL["pytestmark"]
)


@pytest.mark.parametrize("batch", [False, True], ids=["single", "batch"])
def test_publish_rechecks_approval(sandbox, batch):
    box = sandbox
    changes = {}
    for zone, path, text in (
        [("lib", "lib/l.txt", "lib work\n")] if batch else []
    ) + [("app", "app/a.txt", "app work\n")]:
        box.land("wo-cut", zone, zone + "-work")
        tree = box.team / "wo" / zone / (zone + "-work")
        (tree / path).write_text(text)
        box.jj("commit", "-m", zone + " work", cwd=tree)
        box.land("join", zone + "-work")
        _, change, commit = box.land("squash", zone, "-m", zone + " squash").stdout.split()
        box.land("approve", change, commit)
        changes[zone] = (change, commit)

    base = box.git("rev-parse", "main").stdout.strip()
    remote = box.root / "remote.git"
    assert box.git("rev-parse", "refs/heads/main", cwd=remote).stdout.strip() == base
    if batch:
        box.land("land-change", "--all")
    else:
        box.land("land-change", changes["app"][0])
    box.land("send-back", *changes["app"], "--finding", "app/a.txt:1", "2", "needs correction")
    if batch:
        box.land("land-verdict", "pass")
    else:
        box.land("land-verdict", changes["app"][0], "pass", expected=3)

    published = box.land_dir / "v55-published.jsonl"
    rows = [json.loads(line) for line in published.read_text().splitlines()] if published.exists() else []
    assert changes["app"][0] not in [row["change_id"] for row in rows]
    main = box.git("rev-parse", "main").stdout.strip()
    assert json.loads((box.land_dir / "v55-positions.json").read_text())["refs"]["refs/heads/main"] == main
    if batch:
        assert main != base
        assert [row["change_id"] for row in rows] == [changes["lib"][0]]
        assert box.git("show", "main:lib/l.txt").stdout == "lib work\n"
    else:
        assert main == base
        assert box.git("rev-parse", "integration").stdout.strip() == base
    assert box.git("show", "main:app/a.txt").stdout == "app seed\n"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
