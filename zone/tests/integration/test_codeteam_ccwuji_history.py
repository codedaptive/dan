# codechi:test zit
"""Workflow results and the actual objects and refs left in the shared fake repository."""
import contextlib

import pytest
from dan.model.errors import JjError
from dan.model.history import Landing, Squash
from dan.testing.wujiflow import approved_landing, joined_request

REF = "refs/wuji/squash/a"


@pytest.fixture
def joined(history, tmp_path):
    return joined_request(history.wuji, tmp_path, subject="work")


@pytest.fixture
def reviewed(history, joined, tmp_path):
    return history.wuji.squash(tmp_path, "a", "review a")


@pytest.mark.parametrize("message", ["review a", "--json"])
def test_squash(history, tmp_path, joined, message):
    git = history.git
    result = history.squash(tmp_path, joined, "main", "zone/a", message)
    assert result.conflicted is False
    assert result.commit_id == git.resolve(tmp_path, REF)
    assert git.ref_message(tmp_path, REF).splitlines()[0] == message
    assert result.change_id and result.change_id == git.trailer(tmp_path, REF, "Wuji-Change-Id")
    assert git.blob(tmp_path, f"{result.commit_id}:a/file") == b"request work\n"


@pytest.mark.parametrize("scenario,expected", [
    ("squash", [("kheld1", "kheld2")]),
    ("rework", [("kheld1",)]),
    ("settled-retry", [("kheld1",), ("kheld1",)]),
    ("default", [()]),
])
def test_squash_without(history, tmp_path, joined, scenario, expected):
    if scenario == "rework":
        history.wuji.squash(tmp_path, "a", "review a")
    calls = []

    class Recorder:
        def squash(self, repo, zone, message, **kwargs):
            calls.append(kwargs)
            if scenario == "settled-retry" and len(calls) == 1:
                error = JjError("paused")
                error.answer = {"outcome": "zone-paused", "paused_folder": str(tmp_path / "paused")}
                raise error
            return {"verb": "squash", "ok": True, "outcome": "squashed", "change_id": "kchange", "commit": "abc"}

        def status(self, folder, *, wait=True):
            return {}

    history.wuji = Recorder()
    lock = lambda path: contextlib.nullcontext()
    if scenario == "rework":
        history.rework(tmp_path, joined, "main", "zone/a", lock=lock, without=("kheld1",))
    elif scenario == "default":
        history.squash(tmp_path, joined, "main", "zone/a", "review a", lock=lock)
    else:
        held = ("kheld1", "kheld2") if scenario == "squash" else ("kheld1",)
        history.squash(tmp_path, joined, "main", "zone/a", "review a", lock=lock, without=held)
    assert [call.get("without") for call in calls] == expected


@pytest.mark.parametrize("scenario", ["commit", "change-id", "change-prefix", "conflicted"])
def test_land(history, tmp_path, reviewed, scenario):
    git, wuji = history.git, history.wuji
    if scenario == "conflicted":
        joined_request(wuji, tmp_path, "r2", "a/file", "other work\n", zone="b")
        other = wuji.squash(tmp_path, "b", "review b")
        approved_landing(wuji, tmp_path, reviewed["commit"])
        wuji.publish(tmp_path, push=False)
        reviewed = other
    wuji.add_evidence(tmp_path, "approval", reviewed["commit"])
    revision = {"change-id": reviewed["change_id"], "change-prefix": reviewed["change_id"][:8]}
    result = history.land(tmp_path, tmp_path, "integration", revision.get(scenario, reviewed["commit"]), "land a")
    if scenario == "conflicted":
        assert result == Landing(False, None, ("a/file",), ())
    else:
        assert result.landed is True
        assert result.position == git.resolve(tmp_path, "integration")
        assert result.conflicts == ()
        assert git.blob(tmp_path, "integration:a/file") == b"request work\n"


def test_publish(history, tmp_path, reviewed):
    git = history.git
    approved_landing(history.wuji, tmp_path, reviewed["commit"])
    base = git.resolve(tmp_path, "main")
    target = git.resolve(tmp_path, "integration")
    assert history.publish(tmp_path, "main", "integration", base) == target
    assert git.resolve(tmp_path, "main") == target
    assert git.remote_refs(tmp_path, "origin")["refs/heads/main"] == target


def test_reset_integration(history, tmp_path, reviewed):
    approved_landing(history.wuji, tmp_path, reviewed["commit"])
    base = history.git.resolve(tmp_path, "main")
    assert history.reset_integration(tmp_path, "integration", "main") == base
    assert history.git.resolve(tmp_path, "integration") == base


def test_withdraw(history, tmp_path, joined, reviewed):
    kept = []
    result = history.withdraw(tmp_path, joined, "main", "zone/a", keep=kept.append)
    assert result == Squash(reviewed["change_id"], reviewed["commit"], False)
    assert kept == [reviewed["commit"]]
    assert not history.git.refs(tmp_path, (REF,))


@pytest.mark.parametrize("scenario", ["more-work", "relabel", "dash-message", "absent"])
def test_rework(history, tmp_path, joined, scenario):
    git, wuji = history.git, history.wuji
    if scenario == "absent":
        with pytest.raises(JjError, match="zone zone/a has no squash to rework"):
            history.rework(tmp_path, joined, "main", "zone/a")
        return
    wuji.squash(tmp_path, "a", "a: first")
    before = git.resolve(tmp_path, REF)
    change = git.trailer(tmp_path, REF, "Wuji-Change-Id")
    assert change
    if scenario == "more-work":
        joined_request(wuji, tmp_path, "r2", "a/new-file", "new work\n", subject="more work")
    message = {"relabel": "a: relabel", "dash-message": "-x relabel"}.get(scenario)
    result = history.rework(tmp_path, joined, "main", "zone/a", message=message)
    after = git.resolve(tmp_path, REF)
    assert result == Squash(change, after, False)
    assert git.trailer(tmp_path, REF, "Wuji-Change-Id") == change
    full = git.ref_message(tmp_path, REF)
    assert full.splitlines()[0] == (message or "a: first")
    if scenario == "more-work":
        assert after != before
        assert git.blob(tmp_path, f"{after}:a/new-file") == b"new work\n"
        paragraphs = full.split("\n\n")
        assert paragraphs[0] == "a: first"
        assert [p for p in paragraphs if p and all(line.startswith("- ") for line in p.splitlines())] == [
            "- r1: work\n- r2: more work"]
        assert full.count("Wuji-Change-Id:") == 1


@pytest.mark.parametrize("rework,expected", [(False, True), (True, False)])
def test_unchanged_since(history, tmp_path, reviewed, rework, expected):
    if rework:
        joined_request(history.wuji, tmp_path, "r2", "a/extra", "more work\n")
    history.wuji.squash(tmp_path, "a", "review updated")
    assert history.unchanged_since(tmp_path, reviewed["change_id"], reviewed["commit"]) is expected


def test_show(history, tmp_path, reviewed):
    text = history.show(tmp_path, reviewed["change_id"])
    assert "a/file" in text
    assert "+request work" in text


def test_show_after_move(history, tmp_path, reviewed):
    joined_request(history.wuji, tmp_path, "r2", "a/extra", "more work\n")
    history.wuji.advance_origin()
    history.wuji.squash(tmp_path, "a", "review updated")
    assert history.show(tmp_path, reviewed["change_id"], approved=reviewed["commit"]) == "a/extra"


def test_fix_folder(history, tmp_path, reviewed):
    git, wuji = history.git, history.wuji
    change = git.trailer(tmp_path, REF, "Wuji-Change-Id")
    parent = tmp_path / "fixes"
    history.files.ensure_folder(parent)
    result_change, commit, folder, name = history.fix_folder(tmp_path, parent, change, ["a"])
    assert result_change == change
    assert name == "fix-" + change[:12]
    assert folder == parent / name
    assert history.files.is_dir(folder)
    assert commit == git.resolve(folder) == git.resolve(tmp_path, "zone/a")
    assert git.current_branch(folder) == f"req/a/{name}"
    assert str(folder) in [tree.path for tree in git.worktrees(tmp_path)]
    wuji.save(folder, (), "fix")
    history.remove_folder(tmp_path, zone="a", request=name)
    assert not history.files.exists(folder)


def test_commit_files(history, tmp_path, reviewed):
    zone = tmp_path / "zone"
    history.wuji.zone_folder(tmp_path, "a", zone)
    history.wuji.write(zone, "a/file", "zone edit\n")
    commit = history.commit_files(zone, ["a/file"], "zone edit")
    assert commit == history.git.resolve(tmp_path, "zone/a")
    assert history.git.log(tmp_path, (commit,), limit=1)[0].message.splitlines()[0] == "zone edit"


@pytest.mark.parametrize("rework", [False, True], ids=["fold", "rework-new-request"])
def test_fold_fix(history, tmp_path, rework):
    wuji = history.wuji
    request = joined_request(wuji, tmp_path, text="initial work\n")
    original = history.squash(tmp_path, request, "main", "zone/a", "review")
    joined_request(wuji, tmp_path, "fix1", text="fixed work\n")
    result, _ = history.fold_fix(tmp_path, "zone/a", "fix1")
    assert result.change_id == original.change_id
    assert result.commit_id != original.commit_id
    assert history.git.blob(tmp_path, f"{result.commit_id}:a/file") == b"fixed work\n"
    assert history.files.read_text(tmp_path / ".git/codeteam-squash-zone%2Fa") == original.change_id + "\n"
    assert history.files.read_text(tmp_path / ".git/codeteam-commit-zone%2Fa") == f"{original.change_id} {result.commit_id}\n"
    if rework:
        other = joined_request(wuji, tmp_path, "r2", "a/new-file", "new work\n")
        remade = history.rework(tmp_path, other, "main", "zone/a")
        assert remade.change_id == result.change_id
        assert remade.commit_id != result.commit_id
        assert history.git.ref_message(tmp_path, REF).splitlines()[0] == "a: 3 requests"
