import os
from pathlib import Path

import pytest

import codeteam_kinds_pytest_run as module

SHARE = str((Path(__file__).resolve().parents[2] / "share").resolve())
HEAD = ["py", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
PLUGIN = ["-p", "codeteam_kinds_pytest"]


@pytest.mark.parametrize("cmd, env, kind, expected_cmd, expected_env", [
    (HEAD + ["pkg"], {"PYTHONPATH": "/x", "HOME": "/h"}, "integration",
     HEAD + PLUGIN + ["--codeteam-kind=integration", "pkg"], {"PYTHONPATH": SHARE + os.pathsep + "/x", "HOME": "/h"}),
    (HEAD, {"HOME": "/h"}, "unit", HEAD + PLUGIN + ["--codeteam-kind=unit"], {"PYTHONPATH": SHARE, "HOME": "/h"}),
    (HEAD + ["pkg"], {"PYTHONPATH": ""}, "unit", HEAD + PLUGIN + ["--codeteam-kind=unit", "pkg"],
     {"PYTHONPATH": SHARE}),
], ids=["options-before-path-share-before-inherited", "no-path-no-pythonpath", "empty-pythonpath"])
def test_with_kinds(cmd, env, kind, expected_cmd, expected_env):
    cmd_in, env_in = list(cmd), dict(env)
    assert module.with_kinds(cmd_in, env_in, kind) == (expected_cmd, expected_env)
    assert (cmd_in, env_in) == (cmd, env)
