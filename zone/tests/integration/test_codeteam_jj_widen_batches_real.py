import os
from pathlib import Path
import subprocess

import pytest

import codeteam_jj as jj


pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                       reason="integration group only"),
    pytest.mark.skipif(not Path("/opt/homebrew/bin/jj").is_file(), reason="jj is not installed"),
]


@pytest.mark.parametrize("count, fail_later", [
    # 7,000 paths of 188 bytes, each with its "--add", come to about 1.4 MB: past macOS's 1 MiB ARG_MAX in
    # one call, and only 35 calls of 200, so the row stays quick.
    pytest.param(7_000, False, id="past-arg-limit"),
    pytest.param(1_000, True, id="later-batch-fails"),
])
def test_widen_folder_batches_real(jj_sandbox, monkeypatch, count, fail_later):
    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    subprocess.run(["jj", "git", "init", "."], cwd=jj_sandbox, check=True,
                   capture_output=True, text=True, stdin=subprocess.DEVNULL)
    config = jj_sandbox.parent / "jj.toml"
    before = set(jj.sparse_list(jj_sandbox, config=config))
    paths = [f"{'d' * 60}/{'e' * 60}/{'f' * 60}-{i:05d}" for i in range(count)]
    calls = 0

    def run(argv, **kwargs):
        nonlocal calls
        if "sparse" in argv and "set" in argv:
            calls += 1
            if calls == 2:
                return subprocess.CompletedProcess(argv, 1, "", "injected jj failure")
        return subprocess.run(argv, **kwargs)

    if fail_later:
        with pytest.raises(jj.JjError):
            jj.widen_folder(jj_sandbox, paths, config=config, run=run)
        after = set(jj.sparse_list(jj_sandbox, config=config))
        assert before <= after
        assert set(paths[:200]) <= after
        assert not set(paths[200:]) & after
    else:
        assert jj.widen_folder(jj_sandbox, paths, config=config) == tuple(paths)
        assert set(paths) <= set(jj.sparse_list(jj_sandbox, config=config))
