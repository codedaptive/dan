"""The v5.5 jj-config command contract."""
import contextlib
import importlib.machinery
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "integration"))
from quiet_seed import quiet_seed

ROOT = Path(__file__).resolve().parents[3]
loader = importlib.machinery.SourceFileLoader("cl_v55_jj_config", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)
import codeteam_jj as jj


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)


def build_seed(repo: Path) -> None:
    repo.mkdir()
    with patch.dict(os.environ, {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}):
        git(repo, "init", "-q", "-b", "main")
        quiet_seed(repo)
        (repo / "file.txt").write_text("initial\n")
        git(repo, "add", "file.txt")
        git(repo, "-c", "user.name=fixture", "-c", "user.email=fixture@local", "commit", "-qm", "initial")


# The seed contains Git history only; every config and HOME is created per case.
SEED = tempfile.TemporaryDirectory(prefix="land-v55-jj-config-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"
build_seed(SEED_REPO)


@contextlib.contextmanager
def fixture(v55=True):
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as tmp:
        root = Path(tmp).resolve()
        repo = root / "repo"
        shutil.copytree(SEED_REPO, repo)
        home = root / "home"
        home.mkdir()
        manifest = root / "team.toml"
        manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root / "team"}"\n'
                            f'[land]\nv55 = {str(v55).lower()}\nseed_index = false\n'
                            '[[lanes]]\nname = "app"\npath = "app"\n')
        env = {"HOME": str(home), "GIT_CONFIG_NOSYSTEM": "1",
               "GIT_CONFIG_GLOBAL": str(home / "gitconfig"),
               "CODETEAM_QUEUE_DIR": str(root / "queue")}
        with patch.dict(os.environ, env):
            calls = []

            def fake(argv, **kwargs):
                calls.append((argv, kwargs))
                raise AssertionError("jj must not be called")

            with patch.object(jj, "subprocess", SimpleNamespace(run=fake, DEVNULL=subprocess.DEVNULL)):
                yield SimpleNamespace(root=root, repo=repo, manifest=manifest, calls=calls)


def invoke_success(manifest):
    try:
        result = cl.main([str(manifest), "jj-config"])
    except SystemExit as exc:
        assert exc.code in (0, None)
    else:
        assert result is None


def test_jj_config_creates_fallback_config_without_repo_setup(capsys):
    with fixture() as case:
        invoke_success(case.manifest)
        expected = case.root / "team" / "land" / "jj-config.toml"
        captured = capsys.readouterr()
        assert captured.out == f"{expected}\n"
        assert captured.err == ""
        assert expected.is_file()
        with expected.open("rb") as config:
            assert tomllib.load(config)["user"] == {"name": "codeteam-land", "email": "codeteam@local"}
        assert case.calls == []
        assert not (case.repo / ".jj").exists()
        assert not (case.root / "team" / "land" / "jj-setup.json").exists()


def test_jj_config_writes_repo_git_identity(capsys):
    with fixture() as case:
        git(case.repo, "config", "user.name", "Example Author")
        git(case.repo, "config", "user.email", "author@example.test")
        invoke_success(case.manifest)
        expected = case.root / "team" / "land" / "jj-config.toml"
        captured = capsys.readouterr()
        assert captured.out == f"{expected}\n"
        assert captured.err == ""
        with expected.open("rb") as config:
            assert tomllib.load(config)["user"] == {"name": "Example Author", "email": "author@example.test"}
        assert case.calls == []


def test_jj_config_second_run_is_byte_identical(capsys):
    with fixture() as case:
        invoke_success(case.manifest)
        expected = case.root / "team" / "land" / "jj-config.toml"
        first = capsys.readouterr()
        assert first.out == f"{expected}\n"
        assert first.err == ""
        first_bytes = expected.read_bytes()
        invoke_success(case.manifest)
        second = capsys.readouterr()
        assert second.out == f"{expected}\n"
        assert second.err == ""
        assert expected.read_bytes() == first_bytes
        assert case.calls == []


def test_jj_config_requires_v55(capsys):
    with fixture(v55=False) as case:
        with pytest.raises(SystemExit) as exc:
            cl.main([str(case.manifest), "jj-config"])
        assert exc.value.code == 5
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == "jj-config needs [land] v55\n"
        assert not (case.root / "team" / "land" / "jj-config.toml").exists()
        assert case.calls == []


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
