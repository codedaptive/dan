#!/opt/homebrew/bin/python3 -u
import importlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

setup = importlib.import_module("land-v55-setup")
ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("pin,expected", [
    pytest.param("7bbef45b3bc70855", "toolchain", id="mismatched-wsl-pin"),
    pytest.param("c7059bb19433cc3c", "error", id="matched-wsl-pin"),
])
def test_installed_check_wsl_pin(pin, expected):
    with tempfile.TemporaryDirectory(prefix="land-wsl-pin-", dir=ROOT) as tmp:
        root = Path(tmp)
        home = root / "home"
        home.mkdir()
        clone = root / "clone"
        clone.mkdir()
        env = setup.environment(home)
        # Its own repo, so a check that gets past the compare never runs git in the request folder's repo.
        subprocess.run(["git", "init", "-q", str(clone)], env=env, check=True, capture_output=True)
        cl = setup.load_entry("cl_wsl_pin", run=None, env=env, clear=True, register=True)
        script = root / "land-check"
        script.write_text(cl.REMOTE_CHECK)
        tier = {"host": "t", "shell": "wsl", "toolchain": ["echo one"], "toolchain_fp": pin}
        with patch.dict(os.environ, env, clear=True):
            want = cl.toolchain_fp(tier)
        result = subprocess.run(["sh", str(script), "0123456789abcdef", "true", "echo one", want],
                                cwd=clone, env=env, capture_output=True, text=True)
        assert json.loads(result.stdout.strip().splitlines()[-1])["result"] == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
