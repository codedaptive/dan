# codechi:test zit
"""Sparse files, partner edits, worktree registration and withdrawal in fake checkouts."""
import pytest
from dan.model.errors import JjError
from dan.model.history import JoinResult
from dan.testing.wujiflow import joined_request


@pytest.mark.parametrize("verb", ["request", "need", "remove"])
def test_folder_verbs(history, tmp_path, verb):
    git, wuji = history.git, history.wuji
    folder = tmp_path / "request"
    if verb == "request":
        history.add_request_folder(tmp_path, tmp_path / "zone", folder, "name", "zone/a", ["a"])
        assert git.symbolic_ref(folder) == "refs/heads/req/a/name"
        assert git.working(folder).files["a/file"] == b"base\n"
        return
    wuji.request_folder(tmp_path, "a", "name", folder, ("a",))
    if verb == "need":
        assert git.sparse_paths(folder) == ("a",)
        assert history.widen_folder(folder, ["a", "b"]) == ("b",)
        assert wuji.needs == [(folder, ("b",))]
        assert git.sparse_paths(folder) == ("a", "b")
        assert git.working(folder).files["b/file"] == b"base\n"
    else:
        wuji.save(folder, (), "nothing yet")
        history.remove_folder(tmp_path, zone="a", request="name")
        assert not history.files.exists(folder)
        assert str(folder) not in [tree.path for tree in git.worktrees(tmp_path)]


def test_request_collapses_need(flow, tmp_path):
    from dan.testing.wujiflow import configured_history

    # Exactly 128 paths including their NULs fill the 64 KiB argv budget.
    parent = "x" * 255
    x = [f"{parent}/{i:04d}-".ljust(511, "x") for i in range(129)]
    c = [f"c/{i:04d}-" + "x" * 53 for i in range(3)]
    configured_history(flow, tmp_path, tree={path: path for path in [*x, f"{parent}/extra", *c]})
    folder = tmp_path / "request"
    flow.add_request_folder(tmp_path, tmp_path / "zone", folder, "name", "zone/a", [*x, *c])
    assert flow.wuji.needs == [(folder, (x[-1],)), (folder, ("c",))]
    assert [flow.git.working(folder).files[path].decode() for path in c] == c


@pytest.mark.parametrize("revision", ["zone/a", "integration", ["zone/a", "zone/b"]])
def test_add_zone_folder(history, tmp_path, revision):
    folder = tmp_path / "new-zone"
    if isinstance(revision, list):
        with pytest.raises(JjError) as error:
            history.add_zone_folder(tmp_path, folder, "name", revision, ["a"])
        assert "add_zone_folder" in str(error.value)
        assert "landing sets wait for Wuji's landing on integration and combined integration tests" in str(error.value)
        assert "G6" not in str(error.value) and "G7" not in str(error.value)
        assert not history.files.exists(folder)
        assert str(folder) not in history.git.repositories
    else:
        history.add_zone_folder(tmp_path, folder, "name", revision, ["ignored"])
        assert history.git.current_branch(folder) == revision
        assert history.git.resolve(folder) == history.git.resolve(tmp_path, revision)
        assert history.git.working(folder).files["a/file"] == b"base\n"


@pytest.fixture
def joined_zone(history, tmp_path):
    zone = tmp_path / "zone"
    history.wuji.zone_folder(tmp_path, "a", zone)
    request = joined_request(history.wuji, tmp_path, "r1", "a/joined", "joined work\n")
    return zone, request


@pytest.mark.parametrize("scenario", ["zone", "other-branch", "detached"])
def test_widen_folder(history, tmp_path, joined_zone, scenario):
    zone, _ = joined_zone
    git = history.git
    if scenario == "zone":
        assert history.widen_folder(zone, ["b"]) == ()
        assert git.resolve(zone) == git.resolve(tmp_path, "zone/a")
        assert git.working(zone).files["a/joined"] == b"joined work\n"
        assert git.sparse_paths(zone) == ("a",)
    else:
        if scenario == "detached":
            git.checkout(tmp_path, "main", detached=True)
        before = git.resolve(tmp_path)
        with pytest.raises(JjError) as error:
            history.widen_folder(tmp_path, ["b"])
        assert str(tmp_path) in str(error.value)
        assert git.resolve(tmp_path) == before


def test_sparse_list(history, joined_zone):
    assert history.git.sparse_paths(joined_zone[0]) == ("a",)


def test_add_request_folder(history, tmp_path):
    joined_request(history.wuji, tmp_path, "b1", "b/partner", "partner tip\n", zone="b")
    folder = tmp_path / "new-request"
    history.add_request_folder(tmp_path, tmp_path / "zone", folder, "r1", ["zone/a", "zone/b"], ["a", "b"])
    assert history.git.working(folder).files["b/partner"] == b"partner tip\n"
    assert history.git.current_branch(folder) == "req/a/r1"


@pytest.mark.parametrize("scenario", ["partner-unchanged", "partner-moved", "partner-conflict"])
def test_join(history, tmp_path, scenario):
    git, wuji = history.git, history.wuji
    joined_request(wuji, tmp_path, "b1", "b/partner", "partner tip\n", zone="b")
    folder = tmp_path / "request"
    wuji.request_folder(tmp_path, "a", "r1", folder, ("a", "b"), partners=("b",))
    wuji.write(folder, "a/own", "own work\n")
    if scenario == "partner-conflict":
        wuji.write(folder, "b/file", "request work\n")
    wuji.save(folder, (), "own")
    request_commit = git.resolve(folder)
    zone_before = git.resolve(tmp_path, "zone/a")
    if scenario != "partner-unchanged":
        path = "b/file" if scenario == "partner-conflict" else "b/next"
        joined_request(wuji, tmp_path, "b2", path, "next\n", zone="b")
    result = history.join(tmp_path, folder, "@-", "zone/a", source="some-source")
    if scenario == "partner-conflict":
        assert result == JoinResult("conflicted", {request_commit: ("b/file",)})
        assert git.resolve(tmp_path, "zone/a") == zone_before
        return
    if scenario == "partner-moved":
        assert result == JoinResult("moved", {})
        result = history.join(tmp_path, folder, "@-", "zone/a", source="some-source")
    assert result == JoinResult("joined", {})
    assert git.blob(tmp_path, "zone/a:a/own") == b"own work\n"
    assert "b/partner" not in git.tree_names(tmp_path, "zone/a")


def test_remove_folder(history, tmp_path, joined_zone):
    zone, request = joined_zone
    before = history.git.worktrees(tmp_path)
    with pytest.raises(JjError):
        history.remove_folder(tmp_path, zone="a", request="unknown")
    assert history.git.worktrees(tmp_path) == before
    assert history.files.is_dir(zone) and history.files.is_dir(request)


def test_refresh_with(history, tmp_path):
    wuji, git = history.wuji, history.git
    zone = tmp_path / "zone"
    joined_request(wuji, tmp_path, "b1", "b/partner", "partner\n", zone="b")
    wuji.zone_folder(tmp_path, "a", zone)
    tip = git.resolve(tmp_path, "zone/b")
    merge, partners = history.refresh_with(zone, ("b",))
    assert merge
    assert partners == (("b", tip),)
    assert git.working(zone).files["b/partner"] == b"partner\n"
    assert history.refresh_with(zone) == (None, ())
    assert "b/partner" not in git.working(zone).files


def test_widen_and_narrow(history, tmp_path):
    request = tmp_path / "request"
    history.wuji.request_folder(tmp_path, "a", "r1", request, ("a",))
    before = list(history.wuji.needs)
    assert history.widen_for_run(request, ("b",)) == ("b",)
    assert "b/file" in history.git.working(request).files
    assert history.narrow_folder(request) == ("a",)
    assert "b/file" not in history.git.working(request).files
    assert history.wuji.needs == before
