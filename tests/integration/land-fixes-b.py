#!/opt/homebrew/bin/python3 -u
"""Landing queue/worktree, Git guard, toolchain stream and persisted lane interfaces."""
import contextlib
import hashlib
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

from quiet_seed import quiet_seed
from stub_tmutil import stub_tmutil

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "bin"
LAND = str(BIN / "codeteam-land")
SEED = tempfile.TemporaryDirectory(prefix="land-fixes-b-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"
# Stage 2's team_env runs tmutil on each new team tmp folder; Time Machine is a live OS service (S-33).
STUB_BIN = stub_tmutil(Path(SEED.name) / "stub-bin")


def environment(home: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
               CODETEAM_SESSION="orc", CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"),
               PATH=f"{STUB_BIN}:{os.environ.get('PATH', os.defpath)}")
    return env


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, check=check, capture_output=True, text=True)


def build_seed(repo: Path) -> None:
    (repo / "A").mkdir(parents=True)
    (repo / "A" / "value").write_text("1\n")
    with patch.dict(os.environ, environment(Path(SEED.name) / "seed-home"), clear=True):
        git(repo, "init", "-q", "-b", "main")
        quiet_seed(repo)
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "init")
        git(repo, "branch", "integration")
        git(repo, "branch", "landing")


def load(name: str, path: Path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    loader.exec_module(mod)
    return mod


# Copy only standalone Git history, before hook paths or worktree registrations exist.
build_seed(SEED_REPO)
with patch.dict(os.environ, environment(Path(SEED.name) / "load-home"), clear=True):
    cl = load("cl_fixes_b", BIN / "codeteam-land")
    ct = load("ct_fixes_b", BIN / "codeteam")


@contextlib.contextmanager
def fixture():
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as tmp:
        root = Path(tmp)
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
[land]
check = ""
test = "true"
gates = ""
seed_index = false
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
            # Observe real shell children only at the notice boundary, then join instead of sleeping.
            with patch.object(cl, "subprocess", SimpleNamespace(Popen=start_notice, DEVNULL=subprocess.DEVNULL)):
                real_spawn(cmd, env=env)

        with patch.dict(os.environ, environment(home), clear=True), patch.object(cl, "spawn", spawn_notice):
            case = SimpleNamespace(root=root, repo=repo, manifest=manifest, notices=notices)
            try:
                installed = land(case, "install-hook")
                assert installed.returncode == 0, installed.stdout + installed.stderr
                yield case
            finally:
                for child in notices:
                    child.wait()


def land(case: SimpleNamespace, *args: str) -> subprocess.CompletedProcess:
    stdout, stderr = io.StringIO(), io.StringIO()
    code = 0
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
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


def test_installed_git_guard_refuses_deletion_even_with_pack_refs_in_arguments():
    with fixture() as case:
        refused = git(case.repo, "update-ref", "-d", "refs/heads/integration", check=False)
        assert refused.returncode != 0, refused.stderr
        assert git(case.repo, "rev-parse", "-q", "--verify", "integration", check=False).returncode == 0
        refused = git(case.repo, "-c", "x.y=pack-refs", "update-ref", "-d", "refs/heads/integration", check=False)
        assert refused.returncode != 0, refused.stderr


def test_queue_cancellation_notifies_and_retirement_preserves_untracked_work_and_archive():
    with fixture() as case:
        cut = land(case, "wo-cut", "A", "w1")
        assert cut.returncode == 0, cut.stdout + cut.stderr
        tree = Path(cut.stdout.strip())
        (tree / "A" / "value").write_text("2\n")
        git(tree, "add", "-A")
        git(tree, "-c", "user.name=l", "commit", "-qm", "w1")
        queued = land(case, "land", "w1")
        assert queued.returncode == 0, queued.stdout + queued.stderr
        assert land(case, "wo-retire", "w1").returncode != 0
        cancelled = land(case, "land-cancel", "w1", "--reason", "test")
        assert cancelled.returncode == 0, cancelled.stdout + cancelled.stderr
        assert "w1" not in land(case, "queue").stdout
        assert "taken out of the landing queue" in (case.root / "notify.log").read_text()
        untracked = tree / "A" / "new_work.py"
        untracked.write_text("x = 1\n")
        assert land(case, "wo-retire", "w1").returncode != 0
        assert untracked.exists()
        untracked.unlink()
        retired = land(case, "wo-retire", "w1")
        assert retired.returncode == 0, retired.stdout + retired.stderr
        assert not tree.exists()
        assert git(case.repo, "rev-parse", "refs/archive/wo/w1", check=False).returncode == 0


def test_toolchain_fingerprint_hashes_shell_stdout_and_stderr_as_one_stream():
    with fixture():
        cmd = "echo out; echo err >&2; echo out2"
        want = hashlib.sha1(subprocess.run(["sh", "-c", f"sh -c '{cmd}' 2>&1"],
                                          capture_output=True).stdout).hexdigest()[:16]
        assert cl.toolchain_fp({"toolchain": [cmd]}) == want


def test_installed_git_guard_allows_pack_refs():
    with fixture() as case:
        packed = git(case.repo, "pack-refs", "--all", check=False)
        assert packed.returncode == 0, packed.stderr


def test_manifest_lane_sync_updates_persisted_and_in_memory_ownership():
    with fixture() as case:
        manifest = case.root / "ct.toml"
        manifest.write_text(f'product = "x"\nrepo = "{case.repo}"\nbase = "main"\n'
                            f'worktree_root = "{case.root / "ctroot"}"\n'
                            '[[lanes]]\nname = "A"\npath = "."\nowns = ["A"]\n')
        team = ct.Team(str(manifest))
        team.team_file.parent.mkdir(parents=True, exist_ok=True)
        team.team_file.write_text(json.dumps({"product": "x", "lanes": {"A": {
            "path": ".", "owns": ["src/old"], "job": "", "test": "", "role": "zone", "guide": ""}}}))
        team_json = json.loads(team.team_file.read_text())
        ct.sync_lanes(team, team_json)
        assert json.loads(team.team_file.read_text())["lanes"]["A"]["owns"] == ["A"]
        assert team_json["lanes"]["A"]["owns"] == ["A"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
