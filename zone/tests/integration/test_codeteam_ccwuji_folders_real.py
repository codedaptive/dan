import subprocess

import pytest

from conftest import CCWUJI
from test_codeteam_jj import load_jj


@pytest.mark.parametrize("verb", ["request", "need", "remove"])
def test_ccwuji_folder_verbs(tmp_path, monkeypatch, ccwuji_sandbox, verb):
    _, command, _, make_repo = ccwuji_sandbox
    repo = make_repo("test", ("a", "b"), ("integration", "zone/a"))
    folder = tmp_path / "request"
    jj = load_jj("codeteam_ccwuji_real_folders")
    monkeypatch.setattr(jj, "CCWUJI", CCWUJI, raising=False)
    command(repo, jj.CCWUJI, "init", "--origin", "main", "--integration", "integration",
            "--remote", "origin", "--zone", "a=a", "--require-none", "--json", "--actor", "codeteam-land")
    if verb == "request":
        jj.add_request_folder(repo, tmp_path / "zone", folder, "name", "zone/a", ["a"])
        assert command(folder, "git", "symbolic-ref", "HEAD").strip() == "refs/heads/req/a/name"
        assert (folder / "a" / "file").read_text() == "a"
    else:
        command(repo, jj.CCWUJI, "folder", "request", "a", "name", str(folder),
                "--paths", "a", "--json", "--actor", "codeteam-land")
        if verb == "need":
            assert command(folder, "git", "sparse-checkout", "list").splitlines() == ["a"]
            assert jj.widen_folder(folder, ["a", "b"]) == ("b",)
            assert command(folder, "git", "sparse-checkout", "list").splitlines() == ["a", "b"]
            assert (folder / "b" / "file").read_text() == "b"
        else:
            # ccwuji folder remove refuses a folder with no snapshot ref; in codeteam's flow the agent saved before.
            command(folder, jj.CCWUJI, "save", "nothing yet", "--json")
            jj.remove_folder(repo, "name")
            assert not folder.exists()
            assert str(folder) not in command(repo, "git", "worktree", "list", "--porcelain")


def test_ccwuji_request_collapses_need(tmp_path, monkeypatch, ccwuji_sandbox):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("test", ("a",), ("integration", "zone/a"))
    for directory in ("x", "c"):
        (repo / directory).mkdir()
    # x stays files (x/extra is not listed) and its 1,075 paths overflow the first argv batch by one; c collapses.
    x = [f"x/{i:04d}-" + "x" * 53 for i in range(1075)] + ["x/extra"]
    c = [f"c/{i:04d}-" + "x" * 53 for i in range(3)]
    for path in [*x, *c]:
        (repo / path).write_text(path)
    command(repo, "git", "add", ".")
    command(repo, "git", "commit", "-m", "add files")
    command(repo, "git", "branch", "-f", "zone/a", "HEAD")
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "a=a", "--require-none", "--actor", "codeteam-land")
    layer = load_jj("codeteam_ccwuji_collapse_real")
    monkeypatch.setattr(layer, "CCWUJI", CCWUJI, raising=False)
    calls = []

    def run(argv, **kwargs):
        calls.append(list(argv))
        return subprocess.run(argv, **kwargs)

    folder = tmp_path / "request"
    layer.add_request_folder(repo, tmp_path / "zone", folder, "name", "zone/a",
                             [*x[:1075], *c], run=run)
    assert [argv for argv in calls if argv[1] == "need"] == [[CCWUJI, "need", x[1074], "--json"],
                                                             [CCWUJI, "need", "c", "--json"]]
    assert [(folder / path).read_text() for path in c] == c


@pytest.fixture
def ccwuji_folders(monkeypatch, ccwuji_sandbox):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    layer = load_jj("codeteam_ccwuji_folder_contract")
    monkeypatch.setattr(layer, "CCWUJI", CCWUJI, raising=False)
    repo = make_repo("test", ("a", "b"), ("integration", "zone/a"))
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
       "--zone", "a=a", "--require-none", "--actor", "codeteam-land")
    return layer, repo, command, ccwuji


@pytest.fixture
def joined_zone(ccwuji_folders):
    layer, repo, git, ccwuji = ccwuji_folders
    zone, request = repo.parent / "zone", repo.parent / "request"
    ccwuji(repo, "folder", "zone", "a", str(zone), "--actor", "codeteam-land")
    ccwuji(repo, "folder", "request", "a", "r1", str(request), "--paths", "a", "--actor", "codeteam-land")
    (request / "a/joined").write_text("joined work\n")
    ccwuji(request, "save", "joined work")
    ccwuji(request, "join")
    return layer, repo, git, ccwuji, zone, request


@pytest.mark.parametrize("revision", ["zone/a", "integration", ["zone/a", "zone/b"]],
                         ids=["zone", "integration", "landing-set"])
def test_ccwuji_contract_add_zone_folder(ccwuji_folders, revision):
    layer, repo, git, _ = ccwuji_folders
    folder = repo.parent / "new-zone"
    if isinstance(revision, list):
        with pytest.raises(layer.JjError) as error:
            layer.add_zone_folder(repo, folder, "name", revision, ["a"])
        assert "add_zone_folder" in str(error.value)
        assert "landing sets wait for Wuji G6/G7" in str(error.value)
        assert not folder.exists()
    else:
        layer.add_zone_folder(repo, folder, "name", revision, ["ignored"])
        assert git(folder, "git", "branch", "--show-current") == revision
        assert git(folder, "git", "rev-parse", "HEAD") == git(repo, "git", "rev-parse", revision)
        assert (folder / "a/file").read_text() == "a"


@pytest.mark.parametrize("scenario", ["zone", "other-branch", "detached"])
def test_ccwuji_contract_widen_folder(joined_zone, scenario):
    layer, repo, git, _, zone, _ = joined_zone
    if scenario == "zone":
        assert layer.widen_folder(zone, ["b"]) == ()
        assert git(zone, "git", "rev-parse", "HEAD") == git(repo, "git", "rev-parse", "zone/a")
        assert (zone / "a/joined").read_text() == "joined work\n"
        assert git(zone, "git", "sparse-checkout", "list").splitlines() == ["a"]
    else:
        if scenario == "detached":
            git(repo, "git", "checkout", "--detach")
        before = git(repo, "git", "rev-parse", "HEAD")
        with pytest.raises(layer.JjError) as error:
            layer.widen_folder(repo, ["b"])
        assert str(repo) in str(error.value)
        assert git(repo, "git", "rev-parse", "HEAD") == before


@pytest.mark.parametrize("revision", ["zone/a", "integration"], ids=["own-zone", "other-revision"])
def test_ccwuji_contract_put_folder_on(joined_zone, revision):
    layer, repo, git, _, zone, _ = joined_zone
    if revision == "zone/a":
        layer.put_folder_on(zone, revision)
        assert git(zone, "git", "rev-parse", "HEAD") == git(repo, "git", "rev-parse", "zone/a")
        assert (zone / "a/joined").read_text() == "joined work\n"
    else:
        before = git(zone, "git", "rev-parse", "HEAD")
        with pytest.raises(layer.JjError) as error:
            layer.put_folder_on(zone, revision)
        assert str(zone) in str(error.value)
        assert revision in str(error.value)
        assert git(zone, "git", "rev-parse", "HEAD") == before


@pytest.mark.parametrize("expected", [("a",)])
def test_ccwuji_contract_sparse_list(joined_zone, expected):
    layer, _, _, _, zone, _ = joined_zone
    assert layer.sparse_list(zone) == expected


@pytest.mark.parametrize("zones", [["zone/a", "zone/b"]], ids=["landing-set"])
def test_ccwuji_contract_add_request_folder(ccwuji_folders, zones):
    layer, repo, git, ccwuji = ccwuji_folders
    git(repo, "git", "branch", "zone/b")
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "a=a", "--zone", "b=b", "--require-none", "--replace", "--actor", "codeteam-land")
    partner = repo.parent / "partner"
    ccwuji(repo, "folder", "request", "b", "b1", str(partner), "--paths", "b", "--actor", "codeteam-land")
    (partner / "b/partner").write_text("partner tip\n")
    ccwuji(partner, "save", "partner")
    ccwuji(partner, "join")
    folder = repo.parent / "new-request"
    layer.add_request_folder(repo, repo.parent / "zone", folder, "r1", zones, ["a", "b"])
    assert (folder / "b/partner").read_text() == "partner tip\n"
    assert git(folder, "git", "branch", "--show-current") == "req/a/r1"


@pytest.mark.parametrize("scenario", ["partner-unchanged", "partner-moved", "partner-conflict"])
def test_ccwuji_contract_join(ccwuji_folders, scenario):
    layer, repo, git, ccwuji = ccwuji_folders
    git(repo, "git", "branch", "zone/b")
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "a=a", "--zone", "b=b", "--require-none", "--replace", "--actor", "codeteam-land")
    partner = repo.parent / "partner"
    ccwuji(repo, "folder", "request", "b", "b1", str(partner), "--paths", "b", "--actor", "codeteam-land")
    (partner / "b/partner").write_text("partner tip\n")
    ccwuji(partner, "save", "partner")
    ccwuji(partner, "join")
    request = repo.parent / "request"
    ccwuji(repo, "folder", "request", "a", "r1", str(request), "--paths", "a", "b", "--with", "b",
           "--actor", "codeteam-land")
    (request / "a/own").write_text("own work\n")
    if scenario == "partner-conflict":
        (request / "b/file").write_text("request work\n")
    ccwuji(request, "save", "own")
    if scenario == "partner-conflict":
        request_commit = git(request, "git", "rev-parse", "HEAD")
        zone_before = git(repo, "git", "rev-parse", "zone/a")
    if scenario in ("partner-moved", "partner-conflict"):
        another = repo.parent / "partner-next"
        ccwuji(repo, "folder", "request", "b", "b2", str(another), "--paths", "b", "--actor", "codeteam-land")
        (another / ("b/file" if scenario == "partner-conflict" else "b/next")).write_text("next\n")
        ccwuji(another, "save", "next")
        ccwuji(another, "join")
    result = layer.join(repo, request, "@-", "zone/a", source="some-source")
    if scenario == "partner-conflict":
        assert result == layer.JoinResult("conflicted", {request_commit: ("b/file",)})
        assert git(repo, "git", "rev-parse", "zone/a") == zone_before
        return
    if scenario == "partner-moved":
        assert result == layer.JoinResult("moved", {})
        result = layer.join(repo, request, "@-", "zone/a", source="some-source")
    assert result == layer.JoinResult("joined", {})
    assert git(repo, "git", "show", "zone/a:a/own") == "own work"
    assert "b/partner" not in git(repo, "git", "ls-tree", "-r", "--name-only", "zone/a").splitlines()


@pytest.mark.parametrize("name", ["unknown"])
def test_ccwuji_contract_remove_folder(joined_zone, name):
    layer, repo, git, _, zone, request = joined_zone
    before = git(repo, "git", "worktree", "list", "--porcelain")
    assert layer.remove_folder(repo, name) is None
    assert git(repo, "git", "worktree", "list", "--porcelain") == before
    assert zone.is_dir() and request.is_dir()


@pytest.mark.parametrize("floor, expected", [
    ("9000000000000000", ['"outcome":"refused"', "under the floor"]),
], ids=["floor-refusal"])
def test_ccwuji_failure_message_carries_answer(ccwuji_folders, floor, expected):
    _, repo, _, ccwuji = ccwuji_folders
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
       "--zone", "a=a", "--floor-bytes", floor, "--require-none", "--replace", "--actor", "codeteam-land")
    with pytest.raises(subprocess.CalledProcessError) as error:
        ccwuji(repo, "folder", "zone", "a", str(repo.parent / "zone"), "--actor", "codeteam-land")
    for text in expected:
        assert text in str(error.value)
