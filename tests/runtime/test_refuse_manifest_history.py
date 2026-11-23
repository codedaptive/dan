import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

import pytest


@pytest.mark.parametrize(
    ("land", "expected_code"),
    [
        pytest.param("", 0, id="absent"),
        pytest.param('history = "jj"\n', 0, id="jj"),
        pytest.param('history = "mr"\n', 0, id="mr"),
        pytest.param('history = "git"\n', 1, id="git"),
        pytest.param("history = 3\n", 1, id="number"),
        pytest.param(None, 1, id="land-string"),
    ],
)
def test_refuse_manifest_history(land, expected_code, tmp_path, capsys, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    manifests = tmp_path / "manifests"
    manifests.mkdir()
    manifest = manifests / "team.toml"
    manifest.write_text(
        'product = "scratch"\n'
        f'repo = {json.dumps(str(repo))}\n'
        'base = "main"\n'
        'integration = "integration"\n'
        f'worktree_root = {json.dumps(str(tmp_path / "team"))}\n'
        + ('land = "x"\n' if land is None else "")
        + '[[lanes]]\nname = "A"\npath = "A"\n'
        + ('' if land is None else '[land]\ncheck = ""\ngates = ""\nseed_index = false\nnotify = "true"\n' + land)
    )
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    for name in ("CT_COMPACT_HOURS", "CT_EXIT_HOURS", "CT_SWAP_IDLE_MIN", "CT_API_RESUME_PER_RUN"):
        env.pop(name, None)
    if "herdr" in env.get("SSH_AUTH_SOCK", ""):
        env.pop("SSH_AUTH_SOCK")
    env["HOME"] = str(tmp_path)
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    with patch.dict(os.environ, env, clear=True):
        loader = importlib.machinery.SourceFileLoader(
            "check_manifests_history", str(Path(__file__).resolve().parents[2] / "bin" / "codeteam-check-manifests")
        )
        spec = importlib.util.spec_from_loader(loader.name, loader)
        checker = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, loader.name, checker)
        loader.exec_module(checker)
        code = checker.main([str(manifests)])
    lines = capsys.readouterr().out.splitlines()
    assert any(line.startswith("FAIL team.toml (history): ") for line in lines) == (expected_code == 1), lines
    assert code == expected_code
