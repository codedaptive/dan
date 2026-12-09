"""A ccwuji request's widen record survives narrowing its sparse checkout."""
import json
import os
from pathlib import Path

import pytest

import codeteam_jj as layer


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP") != "integration",
    reason="requires CODETEAM_TEST_GROUP=integration",
)


def test_widen_needed_after_narrow(seam_repo, tmp_path):
    repo, config, git, ccwuji = seam_repo
    zone = tmp_path / "team" / "zone"
    folder = tmp_path / "team" / "wo" / "a" / "r1"
    folder.parent.mkdir(parents=True)
    ccwuji(repo, "folder", "zone", "a", str(zone), "--actor", "test")
    ccwuji(repo, "folder", "request", "a", "r1", str(folder), "--paths", "a", "--actor", "test")
    land = tmp_path / "team" / "land" / "wo" / "r1.json"
    land.parent.mkdir(parents=True)
    land.write_text(json.dumps({"base": git(folder, "git", "rev-parse", "HEAD")}))

    state = layer.widen_state(folder)
    assert state is not None
    record, now = state
    assert now is not None
    assert record.resolve().parent == Path(git(folder, "git", "rev-parse", "--absolute-git-dir")).resolve()
    record.write_text(json.dumps(now))

    layer.widen_for_run(folder, ["b"], config=config)
    layer.narrow_folder(folder, config=config)
    assert layer.widen_needed(folder) is False
    (folder / "a" / "file").write_text("own change\n")
    assert layer.widen_needed(folder) is True
