# codechi:test zit
import os
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.approval.accept import cmd_approve
from dan.landing.approval.records import approval_files
from dan.landing.approval.send_back import cmd_send_back
from dan.landing.approval.squash import cmd_squash
from dan.landing.approval.storage import approved_commit, save_approval
from dan.landing.land_files import LANDING_FILE
from dan.landing.landing.unapproved import unapproved_members
from dan.landing.moves.locks import approvals_lock
from dan.landing.publication.rows import published_row
from dan.landing.records.lines import append_row
from dan.landing.shared.records import save_record
from dan.paths.landing import PUBLISHED_FILE
from dan.paths.wuji import ccwuji_binary
from dan.program.landing import open_landing


@pytest.fixture
def lone_case(tmp_path, monkeypatch):
    binary = shutil.which(ccwuji_binary(os.path.expanduser, os.path.exists))
    if binary is None:
        pytest.skip("ccwuji is unavailable at the path used by the Wuji port")
    home = tmp_path / "home"
    local_bin = home / ".local/bin"
    local_bin.mkdir(parents=True)
    (local_bin / "ccwuji").symlink_to(binary)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PATH", "/usr/bin:/bin:/usr/sbin:/sbin")
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", "CCDAN_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Test")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "test@example.invalid")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "Test")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "test@example.invalid")
    repo = tmp_path / "repo"
    for zone in ("app", "web"):
        (repo / zone).mkdir(parents=True)
        (repo / zone / "file").write_text("base\n")

    def git(cwd, *args):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    for args in (("init", "-b", "main"), ("config", "user.name", "Test"),
                 ("config", "user.email", "test@example.invalid"), ("add", "."),
                 ("commit", "-m", "base"), ("branch", "integration")):
        git(repo, *args)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        '[land]\nenabled = true\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n'
                        '[[lanes]]\nname = "web"\npath = "web"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    team = ports.team(manifest)
    ports.history.wuji.initialize(repo, "main", "integration", {"app": ["app"], "web": ["web"]})
    ports.history.wuji.zone_folder(repo, "app", tmp_path / "zwt/app")
    app = tmp_path / "wo/app/rwt-APP"
    ports.history.wuji.request_folder(repo, "app", "rwt-APP", app, ("app",))
    (app / "app/file").write_text("app work\n")
    ports.history.wuji.save(app, ("app/file",), "app work")
    ports.history.wuji.join(app)
    return ports, team, git, repo


@pytest.mark.parametrize(
    "case",
    [
        pytest.param("rework-refused", id="rework-refused"),
        pytest.param("rework-refused-batch", id="rework-refused-batch"),
        pytest.param("approve-differing-refused", id="approve-differing-refused"),
        pytest.param("approve-fix-differing-refused", id="approve-fix-differing-refused"),
        pytest.param("approve-same-patch-kept", id="approve-same-patch-kept"),
        pytest.param("send-back-allowed", id="send-back-allowed"),
        pytest.param("after-publish-removed", id="after-publish-removed"),
        pytest.param("after-publish-held", id="after-publish-held"),
        pytest.param("after-back-out-removed", id="after-back-out-removed"),
        pytest.param("after-back-out-batch", id="after-back-out-batch"),
    ],
)
def test_rework_on_integration(lone_case, tmp_path, capsys, case):
    ports, team, git, repo = lone_case
    squash_args = SimpleNamespace(zone="app", message=None, fixes=[])
    cmd_squash(ports, team, squash_args)
    ref = "refs/wuji/squash/app"
    landed = git(repo, "rev-parse", ref)
    change, _ = ports.history.resolve_revision(repo, landed)
    with approvals_lock(ports, team):
        save_approval(ports, team, "app", landed, "review", None)
    member = {"change_id": change, "commit": landed, "zone": "app", "position": landed}
    other = {"change_id": "other", "commit": landed, "zone": "web", "position": landed}
    record = {"batch": [other, member], "position": landed} if case == "rework-refused-batch" else member
    landing_path = team.dir / LANDING_FILE
    if case == "after-back-out-batch":
        save_record(ports, landing_path, {"batch": [other], "position": landed})
    elif case not in ("after-publish-removed", "after-back-out-removed"):
        save_record(ports, landing_path, record)
    if case.startswith("after-publish"):
        append_row(ports.files, team.dir / PUBLISHED_FILE, published_row(ports, member, landed, repo))

    if case == "send-back-allowed":
        capsys.readouterr()
        cmd_send_back(ports, team, SimpleNamespace(change=change, commit=landed,
                                                   finding=[("app/file:1", "2", "code is wrong")]))
        assert approved_commit(ports, team, "app") is None
        assert (team.dir / "sent-back" / f"{change}.json").is_file()
        return

    if case.startswith(("rework-", "after-")) or case in ("approve-differing-refused", "approve-fix-differing-refused"):
        later = tmp_path / "wo/app/rwt-LATER"
        ports.history.wuji.request_folder(repo, "app", "rwt-LATER", later, ("app",))
        (later / "app/later").write_text("later work\n")
        ports.history.wuji.save(later, ("app/later",), "later work")
        ports.history.wuji.join(later)

    if case.startswith("rework-"):
        refs = (ref, "refs/heads/zone/app")
        before = ports.git_history.refs(str(repo), refs)
        capsys.readouterr()
        with pytest.raises(SystemExit) as stopped:
            cmd_squash(ports, team, squash_args)
        output = capsys.readouterr()
        assert stopped.value.code == 5
        assert ports.git_history.refs(str(repo), refs) == before
        assert "rework " not in output.out
        lines = output.err.splitlines()
        assert len(lines) == 1
        assert "app" in lines[0]
        assert all(item["change_id"] in lines[0] for item in record.get("batch", [record]))
        assert landed in lines[0]
        return

    if case.startswith("after-"):
        capsys.readouterr()
        cmd_squash(ports, team, squash_args)
        assert "rework " in capsys.readouterr().out
        current = git(repo, "rev-parse", ref)
        assert git(repo, "rev-parse", f"{current}^{{tree}}") != git(repo, "rev-parse", f"{landed}^{{tree}}")
        cmd_approve(ports, team, SimpleNamespace(change=change, commit=current, with_fix=None))
        assert approved_commit(ports, team, "app") == current
        return

    tree = git(repo, "rev-parse", f"{landed}^{{tree}}" if case == "approve-same-patch-kept" else "zone/app^{tree}")
    parent = git(repo, "rev-parse", f"{landed}^")
    current = git(repo, "commit-tree", tree, "-p", parent, "-m", f"alternate squash\n\nWuji-Change-Id: {change}")
    assert current != landed
    assert (tree == git(repo, "rev-parse", f"{landed}^{{tree}}")) is (case == "approve-same-patch-kept")
    git(repo, "update-ref", ref, current)
    capsys.readouterr()
    if case in ("approve-differing-refused", "approve-fix-differing-refused"):
        with_fix = "rwt-FIX" if case == "approve-fix-differing-refused" else None
        with pytest.raises(SystemExit) as stopped:
            cmd_approve(ports, team, SimpleNamespace(change=change, commit=current, with_fix=with_fix))
        assert stopped.value.code == 5
        assert approved_commit(ports, team, "app") == landed
        if with_fix:
            lines = capsys.readouterr().err.splitlines()
            assert len(lines) == 1
            assert landed in lines[0]
    else:
        cmd_approve(ports, team, SimpleNamespace(change=change, commit=current, with_fix=None))
        assert approved_commit(ports, team, "app") == current
        assert any(row.get("commit_id") == landed for _, row in approval_files(ports, team))
        assert unapproved_members(ports, team, record) == []
