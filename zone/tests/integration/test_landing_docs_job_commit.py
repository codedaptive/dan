# codechi:test zit
import json
import os
import shutil
from pathlib import Path

import pytest
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE, POSITIONS_FILE, SETS_FILE
from dan.landing.publication.single import publish_landing
from dan.landing.shared.records import save_record
from dan.landing.validation.checkout import move_live_checkout
from dan.paths.landing import PUBLISHED_FILE
from dan.paths.wuji import ccwuji_binary
from dan.testing.wujiflow import approved_landing
from test_landing_publish_checked_out import real_case as attached_case
from test_landing_sets_held import make_held_set_case


@pytest.mark.parametrize("checkout", ["detached", "checked-out", "clean-attached"])
def test_single_publish_docs_job(tmp_path, monkeypatch, capsys, checkout):
    if shutil.which(ccwuji_binary(os.path.expanduser)) is None:
        pytest.skip("ccwuji is unavailable at the path used by the Wuji port")
    ports, team, git, repo, app, _, _, _ = make_held_set_case(
        tmp_path, monkeypatch, "lone_shared" if checkout == "checked-out" else "outside_set",
        Path(__file__).resolve().parents[3] / "bin")
    team.m["land"]["jin"] = 0
    team.zone_moves_after_lock = []
    save_record(ports, team.dir / SETS_FILE, {})
    base = git(repo, "rev-parse", "main")
    git(repo, "branch", "integration", base)
    wuji = ports.history.wuji
    wuji.join(app)
    squash = wuji.squash(repo, "app", "app review")
    landed = approved_landing(wuji, repo, squash["commit"])
    integration = team.root / INTEGRATION_FOLDER
    git(repo, "worktree", "add", str(integration), "integration")
    rec = {"zone": "app", "commit": squash["commit"], "change_id": squash["change_id"],
           "position": landed, "changed": [], "base": base, "time": "2026-01-01T00:00:00+00:00"}
    save_record(ports, team.dir / POSITIONS_FILE, {"refs": {"refs/heads/main": base}})
    save_record(ports, team.dir / LANDING_FILE, rec)
    if checkout == "checked-out":
        ports.home = tmp_path / "home"
        (repo / "shared").write_text("edited\n")
        with pytest.raises(SystemExit) as stopped:
            publish_landing(ports, team, squash["change_id"], rec, integration, g7_passed=True)
        assert stopped.value.code == 5
        error = capsys.readouterr().err
        assert str(repo) in error and "has changes at shared" in error
        assert git(repo, "rev-parse", "main") == base
        assert (repo / "shared").read_text() == "edited\n"
        assert not (team.dir / PUBLISHED_FILE).exists()
        assert not (team.root / "land" / "docs-queue.jsonl").exists()
        return
    if checkout == "clean-attached":
        assert git(repo, "symbolic-ref", "HEAD") == "refs/heads/main"
        assert git(repo, "status", "--porcelain", "--untracked-files=no") == ""
    else:
        git(repo, "checkout", "--detach")
    publish_landing(ports, team, squash["change_id"], rec, integration, g7_passed=True)
    [row] = [json.loads(line) for line in (team.dir / PUBLISHED_FILE).read_text().splitlines()]
    [job] = [json.loads(line) for line in (team.root / "land" / "docs-queue.jsonl").read_text().splitlines()]
    assert row["landed"] == landed == git(repo, "rev-parse", "main")
    assert job["squash"] == squash["change_id"]
    assert job["commit"] == landed
    if checkout == "clean-attached":
        assert git(repo, "rev-parse", "--abbrev-ref", "HEAD") == "HEAD"
        assert git(repo, "rev-parse", "HEAD") == git(repo, "rev-parse", "main") == landed
        assert git(repo, "diff", "--cached", "--name-only", landed) == ""
        assert git(repo, "status", "--porcelain", "--untracked-files=no") == ""
        assert (repo / "app/file").read_text() == "app\n"


@pytest.mark.parametrize("work,path,files", [
    pytest.param("staged", "hotfix", {"hotfix": "mine\n", "unrelated": "old\n"}, id="staged"),
    pytest.param("unstaged", "hotfix", {"hotfix": "mine\n", "unrelated": "old\n"}, id="unstaged"),
    pytest.param("untracked", "added", {"hotfix": "old\n", "unrelated": "old\n", "added": "mine\n"}, id="untracked"),
    pytest.param("ignored", "added", {"hotfix": "old\n", "unrelated": "old\n", "added": "mine\n"}, id="ignored"),
    pytest.param("late-ignored", "added", {"hotfix": "old\n", "unrelated": "old\n", "added": "mine\n"},
                 id="late-ignored"),
])
def test_followed_checkout_keeps_work(attached_case, tmp_path, monkeypatch, work, path, files):
    ports, team, git, old, target, _ = attached_case
    ports.root = tmp_path / "tool"
    ports.environment = lambda: ports.env
    ports.diagnostic = print
    git("update-ref", "refs/heads/develop-1.x", target, old)
    late = work == "late-ignored"
    if not late:
        (team.repo / path).write_text("mine\n")
    if work == "staged":
        git("add", path)
    if work in ("ignored", "late-ignored"):
        (team.repo / ".git/info/exclude").write_text(f"{path}\n")
    if work == "ignored":
        assert git("check-ignore", path) == path
    index = git("ls-files", "--stage")
    injected = []
    if late:
        run = ports.proc.run

        def run_after_late_file(argv, **options):
            updates_target = target in argv and (
                ("read-tree" in argv and "-m" in argv and "-u" in argv and "-n" not in argv)
                or ("checkout" in argv and "--detach" in argv and "--no-overwrite-ignore" in argv))
            if updates_target and not injected:
                assert not (team.repo / path).exists()
                (team.repo / path).write_text("mine\n")
                injected.append(argv)
            return run(argv, **options)

        monkeypatch.setattr(ports.proc, "run", run_after_late_file)

    move_live_checkout(ports, team, old, target, attached=("refs/heads/develop-1.x", old))

    if late:
        assert len(injected) == 1
        assert (team.repo / path).read_text() == "mine\n"
        assert git("check-ignore", path) == path
    [(_, kind, note)] = team.notifications
    assert kind == "NOTE"
    assert str(team.repo) in note and path in note
    if late:
        assert git("rev-parse", "--abbrev-ref", "HEAD") == "HEAD"
        assert (git("rev-parse", "HEAD"), git("rev-parse", "develop-1.x")) == (old, target)
    else:
        assert git("symbolic-ref", "HEAD") == "refs/heads/develop-1.x"
        assert git("rev-parse", "HEAD") == git("rev-parse", "develop-1.x") == target
    assert git("ls-files", "--stage") == index
    assert {file.name: file.read_text() for file in team.repo.iterdir() if file.is_file()} == files
