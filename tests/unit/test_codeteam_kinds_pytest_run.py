import os
from pathlib import Path

import pytest

import dan.zone.selection as module

LIB = str((Path(__file__).resolve().parents[2] / "lib").resolve())
HEAD = ["py", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
PLUGIN = ["-p", "dan.program.kinds"]


@pytest.mark.parametrize("cmd, env, kind, expected_cmd, expected_env", [
    (HEAD + ["pkg"], {"PYTHONPATH": "/x", "HOME": "/h"}, "integration",
     HEAD + PLUGIN + ["--codeteam-kind=integration", "pkg"], {"PYTHONPATH": LIB + os.pathsep + "/x", "HOME": "/h"}),
    (HEAD, {"HOME": "/h"}, "unit", HEAD + PLUGIN + ["--codeteam-kind=unit"], {"PYTHONPATH": LIB, "HOME": "/h"}),
    (HEAD + ["pkg"], {"PYTHONPATH": ""}, "unit", HEAD + PLUGIN + ["--codeteam-kind=unit", "pkg"],
     {"PYTHONPATH": LIB}),
], ids=["options-before-path-share-before-inherited", "no-path-no-pythonpath", "empty-pythonpath"])
def test_with_kinds(cmd, env, kind, expected_cmd, expected_env):
    cmd_in, env_in = list(cmd), dict(env)
    assert module.with_kinds(cmd_in, env_in, kind, lib=LIB) == (expected_cmd, expected_env)
    assert (cmd_in, env_in) == (cmd, env)
