#!/opt/homebrew/bin/python3 -u
"""Contract reach joins core's consumers to actual zone-tool package scopes (v5 §4)."""
import contextlib
import importlib.machinery
import importlib.util
import os
import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
SEED = tempfile.TemporaryDirectory(prefix="land-contracts-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"
for path in ("A/schema/events.json", "A/x.py", "B/y.py", "C/z.py",
             "A/Cargo.toml", "B/Cargo.toml", "C/Cargo.toml"):
    destination = SEED_REPO / path
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("1\n")


def environment(home: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"))
    return env


loader = importlib.machinery.SourceFileLoader("cl_contracts", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = cl
with patch.dict(os.environ, environment(Path(SEED.name) / "load-home"), clear=True):
    loader.exec_module(cl)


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
