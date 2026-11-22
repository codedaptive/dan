#!/opt/homebrew/bin/python3 -u
"""The orc ZIT excludes vendored roots named by zit_skip."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import pytest


LAND = Path(__file__).resolve().parents[3] / "bin" / "codeteam-land"


@pytest.mark.parametrize(
    ("extra_roots", "expected"),
    [
        pytest.param((), "zit orc: no zone integration tests", id="vendored-only"),
        pytest.param(("app",), "tests orc (app)", id="skip-is-selective"),
    ],
)
def test_orc_zit_skips_vendored_test_roots(extra_roots, expected):
    with tempfile.TemporaryDirectory(prefix="land-zit-skip-") as temporary:
        root = Path(temporary)
        repo = root / "repo"
        home = root / "home"
        repo.mkdir()
        home.mkdir()
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(("GIT_", "JJ_", "CODETEAM_", "HERDR_"))}
        env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / "config"),
                   GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                   GIT_TERMINAL_PROMPT="0", SSH_AUTH_SOCK=str(root / "unused-ssh"))
        for name in ("kernel", "kernel-grammars", *extra_roots):
            tests = repo / name / "tests"
            tests.mkdir(parents=True)
            (tests / "test_vendor.py").write_text("def test_vendor(): pass\n")
        for args in (("init", "-q", "-b", "main"),
                     ("config", "user.name", "Fixture"),
                     ("config", "user.email", "fixture@local"),
                     ("add", "."), ("commit", "-qm", "seed"),
                     ("branch", "integration")):
            subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True, text=True)
        manifest = root / "team.toml"
        manifest.write_text(
            f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(root / "team"))}\n'
            '[land]\nv55 = true\nseed_index = false\n'
            'zit_skip = ["kernel", "kernel-grammars"]\n'
            'test = "echo RAN {dir}"\n'
        )
        subprocess.run([str(LAND), str(manifest), "wo-cut", "orc", "bootstrap"],
                       cwd=repo, env=env, check=True, capture_output=True, text=True)
        result = subprocess.run([str(LAND), str(manifest), "zit", "orc"],
                                cwd=repo, env=env, capture_output=True, text=True)
        assert result.returncode == 0, result.stdout + result.stderr
        assert expected in result.stdout, result.stdout + result.stderr
        if not extra_roots:
            assert "tests orc (kernel" not in result.stdout, result.stdout
        assert "tests orc (kernel)" not in result.stdout, result.stdout
        assert "tests orc (kernel-grammars)" not in result.stdout, result.stdout


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
