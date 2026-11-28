"""Cached records must not answer from a stale jj workspace."""
import pytest


@pytest.mark.parametrize("case", [
    pytest.param("unmoved", id="unmoved"),
    pytest.param("merge", id="merged-in-from-another-workspace"),
    pytest.param("partner", id="partner-side-moved"),
    pytest.param("job", id="job-submit-refused"),
    pytest.param("landing", id="landing-gate-refused"),
    pytest.param("updated", id="after-update-stale"),
])
def test_cached_record_in_jj_workspace(jj_workspace, partner_merge, case):
    ws, git, jj, tool = jj_workspace
    repo = ws.parent / "repo"
    if case == "partner":
        partner = partner_merge(repo, jj)
        jj(ws, "workspace", "update-stale")
        parents_before = jj(repo, "log", "-r", "ws@", "--no-graph", "-T",
                            'parents.map(|p| p.commit_id()).join("\\n")').splitlines()
        assert len(parents_before) == 2
        head_before = git(ws, "rev-parse", "HEAD")

    test_args = ("test", "--cached", "--key", "k", "--", "sh", "-c", "exit 0")
    assert tool(*test_args).returncode == 0
    record = next(ws.glob(".test-record-*.json"))
    before = record.read_bytes()

    if case in ("merge", "job", "landing", "updated"):
        partner_merge(repo, jj)
    elif case == "partner":
        (repo / "src/p.txt").write_text("partner changed\n")
        jj(repo, "squash", "--into", partner)
        parents_after = jj(repo, "log", "-r", "ws@", "--no-graph", "-T",
                           'parents.map(|p| p.commit_id()).join("\\n")').splitlines()
        assert parents_after[0] == parents_before[0]
        assert parents_after[1] != parents_before[1]
        assert git(ws, "rev-parse", "HEAD") == head_before
    if case == "updated":
        jj(ws, "workspace", "update-stale")
        assert (ws / "src/p.txt").read_text() == "partner\n"

    args = ("job", "submit", "--cached", "--wait", "0", "--key", "k", "--", "sh", "-c", "exit 0")
    answer = tool(*(args if case == "job" else test_args),
                  extra_env={"CODETEAM_LANDING": "1"} if case == "landing" else None)
    if case in ("merge", "partner", "job", "landing"):
        moved_to = jj(repo, "--ignore-working-copy", "log", "-r", "ws@", "--no-graph", "-T", "commit_id")
        assert record.read_bytes() == before
        assert answer.returncode == 5
        assert "REFUSED" in answer.stdout
        assert moved_to[:12] in answer.stdout
    else:
        assert answer.returncode == 0
        assert "REFUSED" not in answer.stdout
        assert ("already recorded" in answer.stdout) == (case == "unmoved")
