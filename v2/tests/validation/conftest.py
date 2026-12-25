import os

import pytest

from dan.contracts.validation.scratch_env import scratch_env


@pytest.fixture(scope="module")
def isolated_memory_env(tmp_path_factory):
    root = tmp_path_factory.mktemp("memory-moot").resolve()
    values = scratch_env(root)
    with pytest.MonkeyPatch.context() as env:
        for key in os.environ.keys() - values.keys():
            env.delenv(key)
        for key, value in values.items():
            env.setenv(key, value)
        env.setenv("CODETEAM_CLAUDE_JSON", str(root / "claude.json"))
        env.setenv("CODETEAM_SESSION", "orc")
        yield root
