#!/opt/homebrew/bin/python3 -u
"""Environment expansion assertion retained pending its CLI-owned unit destination."""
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
SEED = tempfile.TemporaryDirectory(prefix="land-env-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"
SEED_REPO.mkdir()


def environment(home: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"))
    return env


loader = importlib.machinery.SourceFileLoader("cl_env", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = cl
with patch.dict(os.environ, environment(Path(SEED.name) / "load-home"), clear=True):
    loader.exec_module(cl)


def test_team_environment_expands_root_home_and_tilde_pending_cli_unit_coverage():
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as folder:
        root = Path(folder)
        shutil.copytree(SEED_REPO, root / "repo")
        home = root / "home"
        home.mkdir()
        team_root = root / "team"
        # Expansion does not depend on the unrelated tmutil tmp-directory notification.
        (team_root / "land" / "tmp").mkdir(parents=True)
        manifest = root / "team.toml"
        manifest.write_text(f'repo = "{root / "repo"}"\nworktree_root = "{team_root}"\n'
                            '[env]\nA = "{root}/moot/current"\nB = "{home}/x"\nC = "~/y"\n')
        with patch.dict(os.environ, environment(home), clear=True):
            team = cl.Team(manifest, create=True)
            env = cl.team_env(team)
            assert env["A"] == f"{team.root}/moot/current"
            assert env["B"] == f"{team.root}/team/x"
            assert env["C"] == str(home / "y")


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
