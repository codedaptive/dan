# codechi:test zit
import subprocess
import tomllib


def test_branch_step_blank_main(init_git_team, monkeypatch):
    from dan.runtime.init.branch_step import branch_step

    calls = []
    real_run = subprocess.run

    def recording_run(argv, *args, **kwargs):
        calls.append([str(part) for part in argv])
        return real_run(argv, *args, **kwargs)

    monkeypatch.setattr(subprocess, "run", recording_run)
    _, git, make = init_git_team
    session, t = make(extra='[branches]\nmain = ""\n')
    git("commit", "-q", "--allow-empty", "-m", "second")
    git("checkout", "-q", "--detach", "HEAD~1")
    head = git("rev-parse", "HEAD")
    branch_step(session, t, {"product": "p", "lanes": {}}, True)
    lines = t.manifest.read_text().splitlines()
    assert [line for line in lines if line.startswith("main =")] == ['main = "main"']
    assert tomllib.loads(t.manifest.read_text())["branches"]["main"] == "main"
    assert git("rev-parse", "--verify", "refs/heads/main") == head
    assert any("--quiet" in call and "refs/heads/main" in call for call in calls)
    assert not any(call[:1] == ["git"] and "branch" in call and "" in call[call.index("branch") + 1:]
                   for call in calls)
