#!/opt/homebrew/bin/python3 -u
"""Contract reach joins core's consumers to actual zone-tool package scopes (v5 §4)."""
import contextlib
import importlib
import os
import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

setup = importlib.import_module("land-v55-setup")

ROOT = Path(__file__).resolve().parents[3]
SEED = tempfile.TemporaryDirectory(prefix="land-contracts-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"
for path in ("A/schema/events.json", "A/x.py", "B/y.py", "C/z.py",
             "A/Cargo.toml", "B/Cargo.toml", "C/Cargo.toml"):
    destination = SEED_REPO / path
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("1\n")


environment = setup.environment


cl = setup.load_entry("cl_contracts", run=None, env=environment(Path(SEED.name) / "load-home"), clear=True, register=True)


@contextlib.contextmanager
def fixture():
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as folder:
        root = Path(folder)
        repo = root / "repo"
        shutil.copytree(SEED_REPO, repo)
        home = root / "home"
        home.mkdir()
        manifest = root / "team.toml"
        manifest.write_text(f'''repo = "{repo}"
integration = "integration"
worktree_root = "{root / 'team'}"
[[lanes]]
name = "A"
path = "A"
[[lanes]]
name = "B"
path = "B"
[[lanes]]
name = "C"
path = "C"
[land.contracts]
"A/schema/*.json" = ["B"]
''')
        with patch.dict(os.environ, environment(home), clear=True):
            yield cl.Team(manifest, create=True), repo


@pytest.mark.parametrize("files,want", [
    (["A/schema/events.json"], ["A", "B"]),
    (["A/x.py"], ["A"]),
], ids=["contract-reaches-consumer", "ordinary-file-stays-in-zone"])
def test_contract_reach_joins_core_consumers_to_zone_tool_scopes(files, want):
    with fixture() as (team, repo):
        assert cl.reach(team, str(repo), files) == want


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
