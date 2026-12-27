# codechi:test zit
import pytest

from dan.contracts.test_wuji import _refusal
from dan.model.history import Refusal


@pytest.mark.parametrize(
    "case",
    [
        pytest.param("sentence", id="sentence"),
        pytest.param("no-sentence", id="no-sentence"),
        pytest.param("retry-nothing-new", id="retry-nothing-new"),
        pytest.param("push-refused", id="push-refused"),
        pytest.param("check-mismatch", id="check-mismatch"),
        pytest.param("remote-unreachable", id="remote-unreachable"),
        pytest.param("no-remote", id="no-remote"),
        pytest.param("remote-diverged", id="remote-diverged"),
        pytest.param("rebase-replaces", id="rebase-replaces"),
        pytest.param("timeout", id="timeout"),
        pytest.param("dirty-survives", id="dirty-survives"),
    ],
)
def test_save_push(save_push, case):
    rig = save_push(checkpoint_remote=None) if case == "no-remote" else save_push()
    w, folder = rig.w, rig.folder
    initial = rig.local_tip()
    rig.write("a/file", "first edit")

    if case in {"no-sentence", "retry-nothing-new", "remote-diverged", "rebase-replaces"}:
        first = w.save_push(folder, ("a/file",), "s")
        assert first["ok"] is True and first["outcome"] == "pushed"
        assert rig.remote_tip() == first["commit"]
        if case == "no-sentence":
            rig.write("a/file", "second edit")
            answer = w.save_push(folder)
            assert {k: answer[k] for k in ("ok", "outcome", "saved", "commit", "remote", "ref",
                                           "remote_commit", "kept", "reason")} == {
                "ok": True, "outcome": "already-pushed", "saved": [], "commit": first["commit"],
                "remote": "checkpoint", "ref": "refs/heads/req/a/r", "remote_commit": rig.remote_tip(),
                "kept": None, "reason": None,
            }
            assert answer["commit"] == answer["remote_commit"]
            assert "a/file" in answer["unsaved"]
            return
        if case == "retry-nothing-new":
            answer = w.save_push(folder, ("a/file",), "s")
            assert {k: answer[k] for k in ("ok", "exit", "outcome", "saved", "commit", "remote", "ref",
                                           "remote_commit", "unsaved", "kept", "reason")} == {
                "ok": True, "exit": 0, "outcome": "already-pushed", "saved": [], "commit": first["commit"],
                "remote": "checkpoint", "ref": "refs/heads/req/a/r", "remote_commit": rig.remote_tip(),
                "unsaved": [], "kept": None, "reason": None,
            }
            assert answer["commit"] == answer["remote_commit"]
            return
        if case == "rebase-replaces":
            new = rig.rebase()
            answer = w.save_push(folder)
            assert answer["ok"] is True and answer["outcome"] == "pushed"
            assert answer["commit"] == answer["remote_commit"] == rig.remote_tip() == new
            return
        foreign = rig.diverge()
        rig.write("a/file", "second edit")
        answer = _refusal(Refusal.REMOTE_DIVERGED, w.save_push, folder, ("a/file",), "s")
        assert answer["exit"] == 3
        assert rig.remote_tip() == foreign
        return

    if case == "sentence":
        answer = w.save_push(folder, ("a/file",), "save r")
        assert {k: answer[k] for k in ("ok", "exit", "outcome", "saved", "commit", "remote", "ref",
                                       "remote_commit", "unsaved", "kept", "reason")} == {
            "ok": True, "exit": 0, "outcome": "pushed", "saved": [{"path": "a/file", "change": "modified"}],
            "commit": rig.local_tip(), "remote": "checkpoint", "ref": "refs/heads/req/a/r",
            "remote_commit": rig.remote_tip(), "unsaved": [], "kept": None, "reason": None,
        }
        assert answer["commit"] == answer["remote_commit"]
        return

    if case == "no-remote":
        answer = _refusal(Refusal.NO_REMOTE, w.save_push, folder, ("a/file",), "s")
        assert {k: answer[k] for k in ("exit", "saved", "commit", "remote", "ref", "remote_commit",
                                       "unsaved", "kept", "reason")} == {
            "exit": 2, "saved": [], "commit": None, "remote": None, "ref": "refs/heads/req/a/r",
            "remote_commit": None, "unsaved": [], "kept": None, "reason": None,
        }
        assert rig.local_tip() == initial
        return

    if case == "timeout":
        rig.hang()
        _refusal(Refusal.TIMEOUT, w.save_push, folder, ("a/file",), "s", timeout=2)
        assert rig.started()
        return

    if case in {"push-refused", "dirty-survives"}:
        if case == "dirty-survives":
            rig.write("a/extra", "keep this edit")
        rig.refuse_push()
    elif case == "check-mismatch":
        rig.mismatch()
    elif case == "remote-unreachable":
        rig.unreachable()

    reason = Refusal.PUSH_REFUSED if case == "dirty-survives" else Refusal(case)
    answer = _refusal(reason, w.save_push, folder, ("a/file",), "s")
    assert answer["exit"] == {"push-refused": 3, "dirty-survives": 3, "check-mismatch": 5,
                              "remote-unreachable": 5}[case]
    assert rig.local_tip() == answer["commit"] != initial
    if case == "dirty-survives":
        assert rig.text("a/extra") == "keep this edit"
    elif case == "push-refused":
        assert rig.local_tip() != rig.remote_tip()
        rig.allow_push()
        retry = w.save_push(folder)
        assert retry["ok"] is True and retry["outcome"] == "pushed"
        assert rig.remote_tip() == rig.local_tip()
    elif case == "check-mismatch":
        assert answer["remote_commit"] != answer["commit"]
