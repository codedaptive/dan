"""Run Dan as a fresh Python process with a disposable home, queue and working directory."""
import json
import subprocess
import sys

import pytest

from entry_team import entry_environment


@pytest.fixture
def launch(tmp_path):
    def run(*args, env=None, event=None):
        clean = entry_environment(tmp_path, tmp_path, str(args[0]), " ".join(map(str, args[1:])))
        clean.update(PATH="/usr/bin:/bin", PYTHONNOUSERSITE="1")
        clean.update(env or {})
        result = subprocess.run([sys.executable, *args], cwd=tmp_path, env=clean, input=json.dumps(event or {}),
                                text=True, capture_output=True, timeout=30)
        assert "Traceback" not in result.stderr, result.stderr
        return result
    return run
