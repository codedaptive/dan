# codechi:test zit
"""Replay, approval and publication decisions observed in the fake Git object store."""
import pytest
from dan.model.errors import JjError, PublishRefused
from dan.testing.wujiflow import approved_landing, joined_request


@pytest.mark.parametrize("scenario", ["published", "resquash-unchanged", "conflicted",
                                      "current-stale", "current-at-origin"])
def test_move_zones(history, tmp_path, scenario):
    git, wuji = history.git, history.wuji
    folders = {"zone/a": tmp_path / "zone-a"}
    wuji.zone_folder(tmp_path, "a", folders["zone/a"])
    approved = {}
    ref = "refs/wuji/squash/b"
    if scenario != "published":
        folders["zone/b"] = tmp_path / "zone-b"
        wuji.zone_folder(tmp_path, "b", folders["zone/b"])
        path = "a/file" if scenario == "conflicted" else "b/file"
        other = joined_request(wuji, tmp_path, "r2", path, "b work\n", zone="b")
        b_commit = git.resolve(other)
        if scenario != "conflicted":
            b_squash = wuji.squash(tmp_path, "b", "review b")
            if scenario == "resquash-unchanged":
                approved["zone/b"] = b_squash["commit"]
    joined_request(wuji, tmp_path)
    squash = wuji.squash(tmp_path, "a", "review a")
    approved_landing(wuji, tmp_path, squash["commit"])
    wuji.publish(tmp_path, push=False)
    if scenario in ("current-stale", "current-at-origin"):
        wuji.after_publish(tmp_path, "a", ("b",))
        assert git.resolve(tmp_path, ref) == b_squash["commit"]
        if scenario == "current-at-origin":
            b_squash = wuji.squash(tmp_path, "b", "review b")
            approved["zone/b"] = b_squash["commit"]
        answer = wuji.after_publish(tmp_path, "a", ("b",))
        assert "b" in answer["current"]
        assert git.resolve(tmp_path, ref + "^") == git.resolve(
            tmp_path, "main" if scenario == "current-at-origin" else "main^")
    result = history.move_zones(tmp_path, "main", folders, approved=approved, published="zone/a")
    assert result["zone/a"].status == "moved"
    assert result["zone/a"].squash is None
    if scenario == "published":
        return
    move = result["zone/b"]
    if scenario == "conflicted":
        assert move.status == "conflicted"
        assert move.conflicts == {b_commit: ("a/file",)}
        assert move.squash is None
        return
    assert move.status == "moved"
    after = git.resolve(tmp_path, ref)
    if scenario == "current-at-origin":
        assert (move.squash, move.squash_commit) == (None, None)
        assert after == b_squash["commit"]
        return
    assert move.squash == ("pending" if scenario == "current-stale" else "unchanged")
    assert move.squash_commit == after
    assert after != b_squash["commit"]
    assert git.resolve(tmp_path, after + "^") == git.resolve(tmp_path, "main")
    assert git.trailer(tmp_path, after, "Wuji-Change-Id") == b_squash["change_id"]
    assert git.ref_message(tmp_path, ref).splitlines()[0] == "review b"


@pytest.mark.parametrize("read, read_error, raised_text", [
    ("parent", "reading the parent of squash", "parent read failed"),
    ("ahead", "reading whether origin holds squash", "ahead read failed"),
    ("ref", "reading squash refs/wuji/squash/b", "ref read failed"),
])
def test_move_zones_unreadable_squash(history, tmp_path, monkeypatch, read, read_error, raised_text):
    git, wuji = history.git, history.wuji
    base = git.resolve(tmp_path, "main")
    wuji.initialize(tmp_path, "main", "integration", {"a": ["a"], "b": ["b"], "c": ["c"]})
    git.create_branch(tmp_path, "zone/c", base)
    folders = {f"zone/{name}": tmp_path / f"zone-{name}" for name in ("a", "b", "c")}
    for name, folder in folders.items():
        wuji.zone_folder(tmp_path, name.removeprefix("zone/"), folder)
    joined_request(wuji, tmp_path, "r2", "b/file", "b work\n", zone="b")
    b_squash = wuji.squash(tmp_path, "b", "review b")["commit"]
    joined_request(wuji, tmp_path, "r3", "c/file", "c work\n", zone="c")
    wuji.squash(tmp_path, "c", "review c")
    joined_request(wuji, tmp_path)
    squash = wuji.squash(tmp_path, "a", "review a")
    approved_landing(wuji, tmp_path, squash["commit"])
    wuji.publish(tmp_path, push=False)
    b_tip = git.resolve(tmp_path, "refs/heads/zone/b")

    if read == "parent":
        parent_and_base = git.parent_and_base

        def unreadable_parent(repo, commit, origin):
            if commit == b_squash:
                raise JjError("parent read failed")
            return parent_and_base(repo, commit, origin)

        monkeypatch.setattr(git, "parent_and_base", unreadable_parent)
    elif read == "ahead":
        ahead = git.ahead

        def unreadable_ahead(repo, base, tip):
            if tip == b_squash:
                raise JjError("ahead read failed")
            return ahead(repo, base, tip)

        monkeypatch.setattr(git, "ahead", unreadable_ahead)
    else:
        refs = git.refs

        def unreadable_refs(repo, prefixes=(), **kwargs):
            if "refs/wuji/squash/b" in prefixes:
                raise JjError("ref read failed")
            return refs(repo, prefixes, **kwargs)

        monkeypatch.setattr(git, "refs", unreadable_refs)

    result = history.move_zones(tmp_path, "main", folders, published="zone/a")
    assert result["zone/a"].status == "moved"
    assert result["zone/a"].squash is None
    move = result["zone/b"]
    assert move.status == "failed"
    assert move.squash is None
    assert move.error.startswith("zone b: ")
    if read != "ref":
        assert b_squash in move.error
    assert read_error in move.error
    assert raised_text in move.error
    assert git.resolve(tmp_path, "refs/wuji/squash/b") == b_squash
    assert git.resolve(tmp_path, "refs/heads/zone/b") == b_tip
    assert result["zone/c"].status == "moved"
    assert result["zone/c"].squash == "pending"


@pytest.mark.parametrize("scenario", ["carried", "joined-again"])
def test_move_zones_carried_only(history, tmp_path, scenario):
    git, wuji = history.git, history.wuji
    folder = tmp_path / "zone-a"
    wuji.zone_folder(tmp_path, "a", folder)
    first = joined_request(wuji, tmp_path, "r1", "a/r1-file", "r1 work\n", subject="first work")
    old = wuji.squash(tmp_path, "a", "review a")["commit"]
    ref = "refs/wuji/squash/a"
    assert git.resolve(tmp_path, ref) == old
    if scenario == "carried":
        joined_request(wuji, tmp_path, "r2", "a/later-file", "later work\n")
    else:
        wuji.write(first, "a/later-file", "later work\n")
        wuji.save(first, (), "later work")
        assert wuji.join(first)["outcome"] == "rebased"
        assert wuji.join(first)["outcome"] == "joined"
    joined_request(wuji, tmp_path, "b1", "b/file", "b work\n", zone="b")
    approved_landing(wuji, tmp_path, wuji.squash(tmp_path, "b")["commit"])
    wuji.publish(tmp_path, push=False)
    origin = git.resolve(tmp_path, "main")
    assert git.resolve(tmp_path, old + "^") != origin
    assert git.resolve(tmp_path, ref) == old
    result = history.move_zones(tmp_path, "main", {"zone/a": folder}, published="zone/b",
                                approved={"zone/a": old})["zone/a"]
    assert result.status == "moved"
    after = git.resolve(tmp_path, ref)
    assert result.squash_commit == after
    if scenario == "joined-again":
        assert result.squash == "pending"
        assert after == old
        assert "request r1 has" in result.error
    else:
        assert result.squash == "unchanged"
        source = git.trailer(tmp_path, after, "Wuji-Squash-Of")
        assert set(git.request_trailers(tmp_path, f"{after}^1..{source}")) == {"r1"}
        assert git.resolve(tmp_path, after + "^") == origin
        files = git.tree_names(tmp_path, after)
        assert "a/r1-file" in files
        assert "a/later-file" not in files
        message = git.ref_message(tmp_path, ref)
        assert [line for line in message.splitlines() if line.startswith("- ")] == ["- r1: first work"]


def test_publish_refuses_when_origin_moved(history, tmp_path):
    git, wuji = history.git, history.wuji
    joined_request(wuji, tmp_path)
    squash = wuji.squash(tmp_path, "a", "review a")
    approved_landing(wuji, tmp_path, squash["commit"])
    expected = git.resolve(tmp_path, "main")
    remote = git.remotes(tmp_path)["origin"]
    git.reset(remote, "main")
    git.working(remote).files["origin-moved"] = b"origin moved\n"
    git.stage(remote)
    moved = git.commit(remote, "move origin")
    with pytest.raises(JjError) as error:
        history.publish(tmp_path, "main", "integration", expected)
    assert git.resolve(tmp_path, "integration") == moved
    assert git.resolve(remote, "main") == moved
    assert git.resolve(tmp_path, "refs/wuji/squash/a") == squash["commit"]
    assert isinstance(error.value, PublishRefused)
    assert error.value.base == "main"
    assert error.value.expected == expected
    assert git.resolve(tmp_path, "main") == moved
    assert error.value.position == moved


def test_move_zones_vanished(history, tmp_path):
    wuji, files = history.wuji, history.files
    joined_request(wuji, tmp_path)
    folders = {f"zone/{name}": tmp_path / f"zone-{name}" for name in ("a", "b")}
    for name, folder in folders.items():
        wuji.zone_folder(tmp_path, name.removeprefix("zone/"), folder)
    other = tmp_path / "b-request"
    wuji.request_folder(tmp_path, "b", "r2", other, ("b",))
    approved_landing(wuji, tmp_path, wuji.squash(tmp_path, "a", "review a")["commit"])
    wuji.publish(tmp_path, push=False)
    files.remove(other / ".git")
    before = history.clock.now()
    result = history.move_zones(tmp_path, "main", folders, published="zone/a")
    assert [result[key].status for key in folders] == ["failed", "failed"]
    assert all("git could not find the git dir of" in result[key].error and str(other) in result[key].error
               for key in folders)
    files.remove_tree(other)
    result = history.move_zones(tmp_path, "main", folders, published="zone/a")
    assert [result[key].status for key in folders] == ["moved", "moved"]
    assert history.clock.now() == before
