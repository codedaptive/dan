"""Zone integration test: codeteam_jj.visible_commits against real jj (rule 11).

A commit rewritten by `jj describe` stays in the repo hidden; visible_commits refuses it, naming its change's current
commit, passes visible commits, and records no jj operation either way.
"""

import os

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("given,refused", [
    pytest.param("old", True, id="hidden-refused"),
    pytest.param("new seed", False, id="visible-pass"),
])
def test_visible_commits_refuses_hidden_and_writes_nothing(real_jj_sandbox, real_jj_tools, given, refused):
    box = real_jj_sandbox
    jj_folders, _record = real_jj_tools
    box.initialize()
    (box.repo / "other/hidden.txt").write_text("first words\n")
    ids = {"old": _record(box, box.repo, "zone-test", "first words"), "seed": box.seed}
    box.jj("describe", "-m", "reworded", cwd=box.repo)
    ids["new"] = box.commit_id("zone-test")
    operation = box.jj("op", "log", "-n1", "--no-graph", "-T", "id")

    commits = [ids[name] for name in given.split()]
    if refused:
        with pytest.raises(jj_folders.JjError) as caught:
            jj_folders.visible_commits(box.repo, commits, config=box.config)
        assert ids["old"] in str(caught.value)
        assert ids["new"] in str(caught.value)
    else:
        assert jj_folders.visible_commits(box.repo, commits, config=box.config) is None
    assert box.jj("op", "log", "-n1", "--no-graph", "-T", "id") == operation
