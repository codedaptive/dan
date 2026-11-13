#!/opt/homebrew/bin/python3 -u
"""codeteam-land's Git guard and queue storage interfaces, plus pending planner moves."""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

HOME = Path(__file__).resolve().parents[2]
LAND = str(HOME / "bin" / "codeteam-land")
SEED = tempfile.TemporaryDirectory(prefix="land-unblock-seed-", dir=HOME)
SEED_REPO = Path(SEED.name) / "repo"


def environment(home: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
               CODETEAM_SESSION="orc", CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"))
    return env


def git(repo: Path, *args: str, check: bool = True, env=None) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, check=check, env=env, capture_output=True, text=True)


def build_seed(repo: Path) -> None:
    (repo / "A" / "tests").mkdir(parents=True)
    (repo / "A" / "x").write_text("1\n")
    (repo / "A" / "tests" / "t").write_text("1\n")
    with patch.dict(os.environ, environment(Path(SEED.name) / "seed-home"), clear=True):
        git(repo, "init", "-q", "-b", "main")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "initial")
        git(repo, "checkout", "-q", "-b", "integration")
        (repo / "A" / "x").write_text("2\n")
        git(repo, "commit", "-qam", "adopted, no trailer")
        git(repo, "branch", "landing")
        git(repo, "checkout", "-q", "main")


# An adopted integration commit predates the hook; copies have no installed hook or worktree.
build_seed(SEED_REPO)
loader = importlib.machinery.SourceFileLoader("cl_unblock", LAND)
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = cl
with patch.dict(os.environ, environment(Path(SEED.name) / "load-home"), clear=True):
    loader.exec_module(cl)


@contextlib.contextmanager
def fixture():
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as tmp:
        root = Path(tmp)
        repo = root / "repo"
        shutil.copytree(SEED_REPO, repo)
        home = root / "home"
        home.mkdir()
        team_root = root / "team"
        manifest = root / "team.toml"
        manifest.write_text(f'''repo = "{repo}"
integration = "integration"
worktree_root = "{team_root}"
[[lanes]]
name = "A"
path = "A"
owns = ["A/tests/live"]
[land]
check = ""
gates = ""
test = "true"
skip_tests = ["A/tests/*"]
notify = "echo {{kind}} {{to}} {{text}} >> {root / 'notify.log'}"
bob_notify = "true"
''')
        notices = []
        real_spawn = cl.spawn

        def start_notice(*args, **kwargs):
            child = subprocess.Popen(*args, **kwargs)
            notices.append(child)
            return child

        def spawn_notice(cmd, env=None):
            # Run the real spawn and real shell; retain children so assertions can join, not sleep.
            with patch.object(cl, "subprocess", SimpleNamespace(Popen=start_notice, DEVNULL=subprocess.DEVNULL)):
                real_spawn(cmd, env=env)

        with patch.dict(os.environ, environment(home), clear=True), patch.object(cl, "spawn", spawn_notice):
            case = SimpleNamespace(root=root, repo=repo, team_root=team_root, manifest=manifest, notices=notices)
            try:
                installed = land(case, "install-hook")
                assert installed.returncode == 0, installed.stdout + installed.stderr
                yield case
            finally:
                for child in notices:
                    child.wait()


def land(case: SimpleNamespace, *args: str, session: str = "orc") -> subprocess.CompletedProcess:
    stdout, stderr = io.StringIO(), io.StringIO()
    code = 0
    with patch.dict(os.environ, {"CODETEAM_SESSION": session}), \
            contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        try:
            cl.main([str(case.manifest), *args])
        except SystemExit as exc:
            assert exc.code is None or isinstance(exc.code, int)
            code = exc.code or 0
        finally:
            for child in case.notices:
                assert child.wait() == 0
            case.notices.clear()
    return subprocess.CompletedProcess([LAND, str(case.manifest), *args], code, stdout.getvalue(), stderr.getvalue())


def test_git_hook_allows_adopted_base_but_refuses_unrelated_base_and_integration():
    with fixture() as case:
        tip = git(case.repo, "rev-parse", "integration").stdout.strip()
        moved = git(case.repo, "update-ref", "refs/heads/main", tip, check=False,
                    env=dict(os.environ, CODETEAM_LAND_TOOL="1"))
        assert moved.returncode == 0, moved.stderr
        git(case.repo, "checkout", "-q", "--detach")
        (case.repo / "A" / "x").write_text("9\n")
        git(case.repo, "commit", "-qam", "not on landing")
        other = git(case.repo, "rev-parse", "HEAD").stdout.strip()
        refused = git(case.repo, "update-ref", "refs/heads/main", other, check=False)
        assert refused.returncode != 0 and "only codeteam-land" in refused.stderr, refused.stderr
        refused = git(case.repo, "update-ref", "refs/heads/integration", other, check=False)
        assert refused.returncode != 0, refused.stderr


def test_queue_storage_prunes_landed_entry_sets_unknown_aside_and_notifies():
    with fixture() as case:
        state = case.team_root / "land"
        queue = state / "queue"
        (state / "wo" / "gone.landed.json").write_text(
            json.dumps({"wo": "gone", "zone": "A", "tree": str(case.root / "x")}))
        (queue / "0-1-gone.json").write_text(
            json.dumps({"wos": ["gone"], "queued": "2026-11-09T18:50:00-06:00", "state": "waiting"}))
        (queue / "0-2-ghost.json").write_text(
            json.dumps({"wos": ["ghost"], "queued": "2026-11-09T18:50:00-06:00", "state": "waiting"}))
        result = land(case, "queue-run", "--once")
        assert result.returncode == 0, result.stdout + result.stderr
        assert not (queue / "0-1-gone.json").exists()
        assert (state / "queue-stale" / "0-2-ghost.json").exists()
        assert "no record (ghost)" in (case.root / "notify.log").read_text()
        refused = land(case, "land-next", "gone")
        assert refused.returncode != 0 and "has landed" in refused.stderr, refused.stderr


def test_landing_planner_skips_integration_folder_and_defaults_to_unit():
    # Retain both assertions until the CLI owner's separately coordinated unit destination exists.
    with fixture() as case:
        team = cl.Team(str(case.manifest))
        (case.repo / "A" / "tests" / "live").mkdir()
        steps = cl.zone_tests(team, str(case.repo), "A", "land")
        assert [name for name, _ in steps] == ["tests A (A)"], steps
        assert cl.team_env(team).get("GROUP") == "unit"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
