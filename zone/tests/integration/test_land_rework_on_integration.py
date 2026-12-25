# codechi:test zit
import shlex
from types import SimpleNamespace

import pytest

from dan.landing.approval.accept import cmd_approve
from dan.landing.approval.records import approval_files
from dan.landing.approval.send_back import cmd_send_back
from dan.landing.approval.squash import cmd_squash
from dan.landing.approval.storage import approved_commit, save_approval
from dan.landing.folders.zit import cmd_zit
from dan.landing.land_files import LANDING_FILE, RETIRED_SETS_DIR, SETS_FILE
from dan.landing.landing.unapproved import unapproved_members
from dan.landing.moves.locks import approvals_lock
from dan.landing.publication.rows import published_row
from dan.landing.records.lines import append_row
from dan.landing.shared.records import save_record
from dan.paths.landing import PUBLISHED_FILE
from test_landing_squash_moved_tip import lone_case


@pytest.mark.parametrize(
    "case",
    [
        pytest.param("rework-refused", id="rework-refused"),
        pytest.param("rework-refused-batch", id="rework-refused-batch"),
        pytest.param("approve-differing-refused", id="approve-differing-refused"),
        pytest.param("approve-same-patch-kept", id="approve-same-patch-kept"),
        pytest.param("send-back-allowed", id="send-back-allowed"),
        pytest.param("after-publish-removed", id="after-publish-removed"),
        pytest.param("after-publish-held", id="after-publish-held"),
        pytest.param("after-back-out-removed", id="after-back-out-removed"),
        pytest.param("after-back-out-batch", id="after-back-out-batch"),
    ],
)
def test_rework_on_integration(lone_case, tmp_path, capsys, case):
    ports, team, git, repo, _ = lone_case
    team.m["land"]["jin"] = 0
    squash_args = SimpleNamespace(zone="app", message=None, fixes=[])
    zit_args = SimpleNamespace(zone="app", fresh=False)
    cmd_zit(ports, team, zit_args)
    cmd_squash(ports, team, squash_args)
    ref = "refs/wuji/squash/app"
    landed = git(repo, "rev-parse", ref)
    change, _ = ports.history.resolve_revision(repo, landed)
    with approvals_lock(ports, team):
        save_approval(ports, team, "app", landed, "review", None)
    member = {"change_id": change, "commit": landed, "zone": "app", "position": landed}
    other = {"change_id": "other", "commit": landed, "zone": "web", "position": landed}
    record = {"batch": [other, member]} if case == "rework-refused-batch" else member
    landing_path = team.dir / LANDING_FILE
    if case == "after-back-out-batch":
        save_record(ports, landing_path, {"batch": [other]})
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

    if case.startswith("rework-") or case.startswith("after-") or case == "approve-differing-refused":
        later = tmp_path / "wo/app/rwt-LATER"
        ports.history.wuji.request_folder(repo, "app", "rwt-LATER", later, ("app",))
        (later / "app/later").write_text("later work\n")
        ports.history.wuji.save(later, ("app/later",), "later work")
        ports.history.wuji.join(later)
        cmd_zit(ports, team, zit_args)

    if case.startswith("rework-"):
        refs = (ref, "refs/heads/zone/app")
        before = ports.git_history.refs(str(repo), refs)
        capsys.readouterr()
        try:
            cmd_squash(ports, team, squash_args)
        except SystemExit as stopped:
            code = stopped.code
        else:
            code = 0
        output = capsys.readouterr()
        assert code == 5
        assert ports.git_history.refs(str(repo), refs) == before
        assert "rework " not in output.out
        lines = output.err.splitlines()
        assert len(lines) == 1
        assert "app" in lines[0] and change in lines[0]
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

    tree = git(repo, "rev-parse", "zone/app^{tree}" if case == "approve-differing-refused" else f"{landed}^{{tree}}")
    parent = git(repo, "rev-parse", f"{landed}^")
    current = git(repo, "commit-tree", tree, "-p", parent, "-m", f"alternate squash\n\nWuji-Change-Id: {change}")
    assert current != landed
    assert (tree == git(repo, "rev-parse", f"{landed}^{{tree}}")) is (case == "approve-same-patch-kept")
    git(repo, "update-ref", ref, current)
    capsys.readouterr()
    try:
        cmd_approve(ports, team, SimpleNamespace(change=change, commit=current, with_fix=None))
    except SystemExit as stopped:
        code = stopped.code
    else:
        code = 0
    if case == "approve-differing-refused":
        assert code == 5
        assert approved_commit(ports, team, "app") == landed
    else:
        assert code == 0
        assert any(row.get("commit_id") == landed for _, row in approval_files(ports, team))
        assert unapproved_members(ports, team, record) == []


@pytest.mark.parametrize("state", ["live", "retired"])
def test_set_member_approval_notice_waits(lone_case, monkeypatch, state):
    ports, team, git, repo, _ = lone_case
    team.m["land"]["jin"] = 0
    cmd_zit(ports, team, SimpleNamespace(zone="app", fresh=False))
    cmd_squash(ports, team, SimpleNamespace(zone="app", message=None, fixes=[]))
    commit = git(repo, "rev-parse", "refs/wuji/squash/app")
    record = {"named": "2026-12-15", "g4": None, "members": [
        {"zone": "app", "wo": "OTHER", "outcome": "released"},
        {"zone": "web", "wo": "WEB", "outcome": "kept"},
    ]}
    if state == "retired":
        ports.files.ensure_folder(team.dir / RETIRED_SETS_DIR)
        save_record(ports, team.dir / RETIRED_SETS_DIR / "pair.retired.json", record)
        ports.files.remove(team.wo_file("OTHER"))
        ports.files.remove(team.wo_file("WEB"))
    else:
        save_record(ports, team.dir / SETS_FILE, {"pair": record})
    team.m["assistants"] = [{"name": "builder", "agent": "integration-builder"}]
    team.cfg["notify"] = "notify {to} {kind} {text}"
    commands = []
    monkeypatch.setattr(ports.proc, "spawn_detached", lambda argv, **kwargs: commands.append(argv))
    cmd_approve(ports, team, SimpleNamespace(change=commit, commit=commit, with_fix=None))
    notices = [shlex.split(argv[2]) for argv in commands]
    ready = [parts[3] for parts in notices if parts[:3] == ["notify", "builder", "READY"]]
    assert len(ready) == 1
    assert "pair" in ready[0] and "waits for" in ready[0]
    assert "land it now" not in ready[0]
