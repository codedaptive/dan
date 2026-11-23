from contextlib import redirect_stdout
import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

import pytest


CASES = [
    ("absent", "", False),
    ("jj", 'history = "jj"\n', False),
    ("mr", 'history = "mr"\n', False),
    ("git", 'history = "git"\n', True),
    ("number", "history = 3\n", True),
    ("land-string", None, True),
]


@pytest.fixture(scope="module")
def history_check(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("manifest_history")
    repo = tmp_path / "repo"
    repo.mkdir()
    manifests = tmp_path / "manifests"
    manifests.mkdir()
    for name, land, _ in CASES:
        (manifests / f"{name}.toml").write_text(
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
    loader = importlib.machinery.SourceFileLoader(
        "check_manifests_history", str(Path(__file__).resolve().parents[2] / "bin" / "codeteam-check-manifests")
    )
    spec = importlib.util.spec_from_loader(loader.name, loader)
    checker = importlib.util.module_from_spec(spec)
    output = io.StringIO()
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        with patch.dict(os.environ, env, clear=True), patch.dict(sys.modules, {loader.name: checker}):
            with redirect_stdout(output):
                loader.exec_module(checker)
                code = checker.main([str(manifests)])
    finally:
        sys.dont_write_bytecode = dont_write_bytecode
    return code, output.getvalue().splitlines()


@pytest.mark.parametrize(("name", "land", "bad"), CASES, ids=[case[0] for case in CASES])
def test_refuse_manifest_history(name, land, bad, history_check):
    code, lines = history_check
    if bad:
        assert any(line.startswith(f"FAIL {name}.toml (history): ") for line in lines), lines
    else:
        assert not any(line.startswith(f"FAIL {name}.toml ") for line in lines), lines
    assert code == 1
