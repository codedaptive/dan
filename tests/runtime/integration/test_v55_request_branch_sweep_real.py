"""The v5.5 branch sweep removes finished request backups from a scratch remote."""
import json


def test_sweep_landed_branches_request_backups(runtime_codeteam, sweep_quiet_team, pinned_git, tmp_path):
    setup = sweep_quiet_team(True)
    repo, root = setup.repo, setup.root
    remote = tmp_path / "origin.git"
    pinned_git(tmp_path, "init", "--bare", "-q", str(remote))
    pinned_git(repo, "remote", "add", "origin", str(remote))
    pinned_git(repo, "branch", "req/data/rwt-live", "main")
    pinned_git(repo, "branch", "branches/keep", "main")
    pinned_git(repo, "push", "-q", "origin", "main:refs/backup/branches/keep")
    for name in ("done", "live"):
        pinned_git(repo, "push", "-q", "origin", f"main:refs/backup/req/data/rwt-{name}")

    (root / "wo" / "data" / "live").mkdir(parents=True)
    (root / "land").mkdir(parents=True)
    (root / "land" / "v55-published.jsonl").write_text(
        json.dumps({"zone": "data", "wos": ["done", "live"]}) + "\n"
    )
    before = pinned_git(repo, "ls-remote", "origin", "refs/backup/*").decode()
    assert "refs/backup/branches/keep" in before
    assert "refs/backup/req/data/rwt-done" in before
    assert "refs/backup/req/data/rwt-live" in before

    team = runtime_codeteam.Team(str(setup.manifest))
    assert team.backup
    runtime_codeteam.sweep_landed_branches(team, {"lanes": {"data": {}}}, False)

    after = pinned_git(repo, "ls-remote", "origin", "refs/backup/*").decode()
    assert "refs/backup/branches/keep" in after
    assert "refs/backup/req/data/rwt-live" in after
    assert pinned_git(repo, "branch", "--list", "req/data/rwt-live").strip() == b"req/data/rwt-live"
    assert "refs/backup/req/data/rwt-done" not in after
