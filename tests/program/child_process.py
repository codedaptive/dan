"""Run Dan as a fresh Python process with a disposable home, queue and working directory."""
import json
import shutil
import subprocess
import sys

import pytest

from entry_team import ROOT, entry_environment


@pytest.fixture
def launch(tmp_path):
    def run(*args, env=None, event=None):
        clean = entry_environment(tmp_path, tmp_path, str(args[0]), " ".join(map(str, args[1:])))
        clean.update(PYTHONNOUSERSITE="1")
        clean.update(env or {})
        result = subprocess.run([sys.executable, *args], cwd=tmp_path, env=clean, input=json.dumps(event or {}),
                                text=True, capture_output=True, timeout=30)
        assert "Traceback" not in result.stderr, result.stderr
        return result
    return run


@pytest.fixture(scope="module")
def forwarder(tmp_path_factory):
    tool = tmp_path_factory.mktemp("forwarder")
    (tool / "bin").mkdir()
    shutil.copy2(ROOT / "bin/codeteam-mail-forward", tool / "bin/codeteam-mail-forward")
    shutil.copytree(ROOT / "lib/dan", tool / "lib/dan",
                    ignore=shutil.ignore_patterns("__pycache__", "tests", "contracts"))
    (tool / "bin/dan").symlink_to("../lib/dan")
    (tool / "v2/bin").mkdir(parents=True)
    note = tool / "v2/bin/codeteam2"
    note.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$NOTES"\n')
    note.chmod(0o755)
    return tool / "bin/codeteam-mail-forward"
