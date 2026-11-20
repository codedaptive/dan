"""Unit contracts for withdrawing a zone's squash."""
import importlib.machinery
import importlib.util
import subprocess
from contextlib import contextmanager, nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_squash_withdraw", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def unit(monkeypatch):
    class JjError(Exception):
        pass

    class FoldersOpen(JjError):
        def __init__(self, folders):
            self.folders = tuple(folders)
            super().__init__("open")

    events = []

    @contextmanager
    def queue_lock(team):
        events.append("queue enter")
        try:
            yield
        finally:
            events.append("queue exit")

    @contextmanager
    def zit_lock(repo, key, *, lock):
        events.append(("zit enter", repo, key, lock))
        try:
            yield
        finally:
            events.append("zit exit")

    fake = SimpleNamespace(JjError=JjError, FoldersOpen=FoldersOpen, zit_lock=Mock(side_effect=zit_lock),
                           squash_out=Mock(return_value="ID"),
                           withdraw=Mock(return_value=SimpleNamespace(change_id="ID", commit_id="COMMIT", conflicted=False)))
    team = SimpleNamespace(repo=Path("/repo"), m={"base": "main"},
                           c=Mock(side_effect=lambda key, default: default),
                           notify=Mock(side_effect=lambda *args, **kwargs: events.append(("notify", *args))))
    args = SimpleNamespace(zone="app", reason="reason")
    monkeypatch.setattr(cl, "codeteam_jj", fake)
    monkeypatch.setattr(cl, "jj_withdraw", fake.withdraw, raising=False)
    monkeypatch.setattr(cl, "Lock", queue_lock)
    monkeypatch.setattr(cl, "require_v55", Mock(side_effect=lambda *args: events.append(("require", *args))))
    monkeypatch.setattr(cl, "existing_zone_folder", Mock(return_value=Path("/folder")))
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=Path("/config")))
    monkeypatch.setattr(cl, "approved_commit", Mock(return_value=None))
    monkeypatch.setattr(cl, "waiting_landing", Mock(return_value=[]), raising=False)
    monkeypatch.setattr(cl, "save_withdrawal", Mock(side_effect=lambda *args: events.append(("save", *args))), raising=False)
    monkeypatch.setattr(cl, "drop_squash_review", Mock(side_effect=lambda *args: events.append(("drop", *args))), raising=False)
    monkeypatch.setattr(cl, "drop_fixes", Mock(side_effect=lambda *args: events.append(("drop fixes", *args))), raising=False)
    git_result = SimpleNamespace(returncode=0, stdout="", stderr="")

    def git(*args, **kwargs):
        events.append(("git", *args, kwargs))
        return git_result

    def withdraw(*args, **kwargs):
        events.append("withdraw enter")
        if "keep" in kwargs:
            kwargs["keep"]("COMMIT")
        events.append("withdraw return")
        return fake.withdraw.return_value

    fake.withdraw.side_effect = withdraw
    monkeypatch.setattr(cl, "git", Mock(side_effect=git))
    monkeypatch.setattr(cl, "now", Mock(return_value="TIME"))
    monkeypatch.setattr(cl, "save_record", Mock())
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    return SimpleNamespace(fake=fake, team=team, args=args, events=events, git_result=git_result)


def run_refusal(unit, capsys, code, stderr):
    with pytest.raises(SystemExit) as exc:
        cl.cmd_squash_withdraw(unit.team, unit.args)
    assert exc.value.code == code
    assert capsys.readouterr().err == stderr + "\n"


@pytest.mark.parametrize("reason", ["", "  \t"])
def test_blank_reason_refused(unit, capsys, reason):
    unit.args.reason = reason
    run_refusal(unit, capsys, 2, "squash-withdraw app: --reason must give the reason")
    unit.fake.withdraw.assert_not_called()
    cl.require_v55.assert_called_once_with("squash-withdraw", unit.team)
    cl.existing_zone_folder.assert_not_called()
    cl.drop_fixes.assert_not_called()


def test_missing_squash_refused(unit, capsys):
    unit.fake.squash_out.return_value = None
    run_refusal(unit, capsys, 5, "squash-withdraw app: zone/app has no squash out: none is recorded, or it is gone or published (a published squash is never withdrawn)")
    unit.fake.withdraw.assert_not_called()
    cl.drop_fixes.assert_not_called()


def test_waiting_landing_refused(unit, capsys):
    cl.waiting_landing.return_value = ["ID"]
    run_refusal(unit, capsys, 5, "squash-withdraw app: ID is on integration waiting for its verdict: land-verdict ID pass|fail first")
    unit.fake.withdraw.assert_not_called()
    cl.approved_commit.assert_not_called()
    cl.drop_fixes.assert_not_called()


def test_zit_lock_held_refused(unit, capsys):
    unit.fake.zit_lock.side_effect = BlockingIOError()
    run_refusal(unit, capsys, 3, "squash-withdraw app: zone/app holds its ZIT lock (zone tests, a join or a squash running); withdraw again later")
    unit.fake.withdraw.assert_not_called()
    assert unit.events[-1] == "queue exit"
    cl.drop_fixes.assert_not_called()


def test_open_folders_release_locks_before_refusal(unit, capsys, monkeypatch):
    unit.fake.withdraw.side_effect = unit.fake.FoldersOpen(("rwt-WO-1", "rwt-WO-2"))
    die = cl.die

    def record_die(message, code):
        unit.events.append(("die", message, code))
        die(message, code)

    monkeypatch.setattr(cl, "die", record_die)
    message = "squash-withdraw app waits: folders open on its work: rwt-WO-1, rwt-WO-2; join them first: the withdraw waits until they have joined and zit has passed"
    run_refusal(unit, capsys, 3, message)
    assert unit.events[-3:] == ["zit exit", "queue exit", ("die", message, 3)]
    cl.git.assert_not_called()
    cl.save_withdrawal.assert_not_called()
    cl.drop_squash_review.assert_not_called()
    cl.drop_fixes.assert_not_called()
    unit.team.notify.assert_not_called()


@pytest.mark.parametrize("step", ["squash_out", "withdraw"])
def test_jj_error_refused(unit, capsys, step):
    getattr(unit.fake, step).side_effect = unit.fake.JjError("boom")
    run_refusal(unit, capsys, 1, "squash-withdraw app: boom")
    if step == "squash_out":
        unit.fake.withdraw.assert_not_called()
    cl.git.assert_not_called()
    cl.save_withdrawal.assert_not_called()
    cl.drop_squash_review.assert_not_called()
    cl.drop_fixes.assert_not_called()
    unit.team.notify.assert_not_called()


def test_success_records_archives_and_notifies_in_order(unit, capsys):
    assert cl.cmd_squash_withdraw(unit.team, unit.args) is None
    assert capsys.readouterr().out == "withdrew ID COMMIT; kept as refs/archive/squash/ID\n"
    assert unit.events == [
        ("require", "squash-withdraw", unit.team), "queue enter",
        ("zit enter", Path("/repo"), "zone/app", cl.try_exclusive), "withdraw enter",
        ("git", Path("/repo"), "update-ref", "refs/archive/squash/ID", "COMMIT", {"check": False}),
        "withdraw return",
        ("save", unit.team, {"change_id": "ID", "commit_id": "COMMIT", "zone": "app", "reason": "reason",
                             "time": "TIME", "ref": "refs/archive/squash/ID", "approved": None}),
        ("drop", unit.team, "ID"), ("drop fixes", unit.team, "ID"), "zit exit", "queue exit",
        ("notify", "Kong", "NOTE", "ID (zone app) withdrawn at COMMIT: reason. Its review is closed; the zone's next squash is a new change"),
    ]
    cl.existing_zone_folder.assert_called_once_with(unit.team, "squash-withdraw", "app")
    cl.jj_config.assert_called_once_with(unit.team)
    unit.fake.zit_lock.assert_called_once_with(Path("/repo"), "zone/app", lock=cl.try_exclusive)
    unit.fake.squash_out.assert_called_once_with(Path("/repo"), Path("/folder"), "main", "zone/app", config=Path("/config"))
    cl.approved_commit.assert_called_once_with(unit.team, "ID")
    call = unit.fake.withdraw.call_args
    assert call.args == (Path("/repo"), Path("/folder"), "main", "zone/app")
    assert call.kwargs["config"] == Path("/config")
    assert isinstance(call.kwargs["lock"](Path("/unused")), type(nullcontext()))


@pytest.mark.parametrize("error", [OSError("disk"), ValueError("disk")])
def test_drop_fixes_error_warns_and_withdraw_succeeds(unit, capsys, error):
    cl.drop_fixes.side_effect = error
    cl.cmd_squash_withdraw(unit.team, unit.args)
    captured = capsys.readouterr()
    assert captured.out == "withdrew ID COMMIT; kept as refs/archive/squash/ID\n"
    assert captured.err == "squash-withdraw app: ID withdrawn, but its fixes entry was not dropped: disk\n"
    cl.drop_fixes.assert_called_once_with(unit.team, "ID")
    unit.team.notify.assert_called_once_with(
        "Kong", "NOTE", "ID (zone app) withdrawn at COMMIT: reason. Its review is closed; the zone's next squash is a new change"
    )


def test_withdraw_keep_git_failure_preserves_review_and_releases_locks(unit, capsys):
    unit.git_result.returncode = 1
    unit.git_result.stderr = "  permission denied \n"
    run_refusal(unit, capsys, 1, "squash-withdraw app: could not keep COMMIT as refs/archive/squash/ID: permission denied; nothing is withdrawn: ID is still out and its review stands; withdraw again")
    assert unit.events == [
        ("require", "squash-withdraw", unit.team), "queue enter",
        ("zit enter", Path("/repo"), "zone/app", cl.try_exclusive), "withdraw enter",
        ("git", Path("/repo"), "update-ref", "refs/archive/squash/ID", "COMMIT", {"check": False}),
        "zit exit", "queue exit",
    ]
    cl.git.assert_called_once_with(Path("/repo"), "update-ref", "refs/archive/squash/ID", "COMMIT", check=False)
    cl.save_withdrawal.assert_not_called()
    cl.drop_squash_review.assert_not_called()
    cl.drop_fixes.assert_not_called()
    unit.team.notify.assert_not_called()


def test_withdraw_keep_retry_after_git_failure_finishes_normally(unit, capsys):
    unit.git_result.returncode = 1
    unit.git_result.stderr = "permission denied\n"
    run_refusal(unit, capsys, 1, "squash-withdraw app: could not keep COMMIT as refs/archive/squash/ID: permission denied; nothing is withdrawn: ID is still out and its review stands; withdraw again")
    unit.git_result.returncode = 0
    unit.git_result.stderr = ""
    assert cl.cmd_squash_withdraw(unit.team, unit.args) is None
    captured = capsys.readouterr()
    assert captured.out == "withdrew ID COMMIT; kept as refs/archive/squash/ID\n"
    assert captured.err == ""
    assert cl.git.call_count == 2
    cl.save_withdrawal.assert_called_once_with(unit.team, {
        "change_id": "ID", "commit_id": "COMMIT", "zone": "app", "reason": "reason",
        "time": "TIME", "ref": "refs/archive/squash/ID", "approved": None,
    })
    cl.drop_squash_review.assert_called_once_with(unit.team, "ID")
    unit.team.notify.assert_called_once_with(
        "Kong", "NOTE", "ID (zone app) withdrawn at COMMIT: reason. Its review is closed; the zone's next squash is a new change")


@pytest.mark.parametrize("approved, recipients", [(None, ["Kong"]), ("APPROVED", ["Kong", "Nagatha"])])
def test_withdraw_notes_are_not_fresh(unit, approved, recipients):
    cl.approved_commit.return_value = approved
    cl.cmd_squash_withdraw(unit.team, unit.args)
    assert [call.args[0] for call in unit.team.notify.call_args_list] == recipients
    for call in unit.team.notify.call_args_list:
        assert call.args[1] == "NOTE"
        assert call.kwargs.get("fresh") is not True


def test_approved_squash_notifies_nagatha(unit):
    cl.approved_commit.return_value = "APPROVED"
    cl.cmd_squash_withdraw(unit.team, unit.args)
    assert unit.events[-1] == ("notify", "Nagatha", "NOTE", "ID (zone app) withdrawn: reason. It was approved at APPROVED; it is not landed")
    assert cl.save_withdrawal.call_args.args[1]["approved"] == "APPROVED"


def test_conflicted_work_reports_and_exits_two(unit, capsys):
    unit.fake.withdraw.return_value.conflicted = True
    run_refusal(unit, capsys, 2, "squash-withdraw app: the work moved onto main is conflicted: a lead resolves it, and zit runs again before the next squash")
    assert cl.save_withdrawal.call_count == 1
    assert unit.team.notify.call_count == 1


def test_parser_requires_reason_before_team(monkeypatch, capsys):
    team = Mock()
    monkeypatch.setattr(cl, "Team", team)
    with pytest.raises(SystemExit) as exc:
        cl.main(["m.toml", "squash-withdraw", "app"])
    assert exc.value.code == 2
    assert "the following arguments are required: --reason" in capsys.readouterr().err
    team.assert_not_called()


def test_parser_dispatches_with_reason(monkeypatch):
    team = Mock()
    command = Mock()
    monkeypatch.setattr(cl, "Team", Mock(return_value=team))
    monkeypatch.setattr(cl, "cmd_squash_withdraw", command, raising=False)
    cl.main(["m.toml", "squash-withdraw", "app", "--reason", "x"])
    assert command.call_count == 1
    assert command.call_args.args[0] is team
    assert command.call_args.args[1].zone == "app"
    assert command.call_args.args[1].reason == "x"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
