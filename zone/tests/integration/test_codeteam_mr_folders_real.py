import subprocess

import pytest

from test_codeteam_jj import load_jj


@pytest.mark.parametrize("verb", ["request", "need", "remove"])
def test_mr_folder_verbs(tmp_path, mr_sandbox, verb):
    config, command, _, make_repo = mr_sandbox
    repo = make_repo("test", ("a", "b"), ("integration", "zone/a"))
    folder = tmp_path / "request"
    jj = load_jj("codeteam_mr_real_folders")
    command(repo, jj.MR, "init", "--origin", "main", "--integration", "integration",
            "--remote", "origin", "--zone", "a=a", "--json", "--actor", "codeteam-land")
    if verb == "request":
        jj.add_request_folder(repo, tmp_path / "zone", folder, "name", "zone/a", ["a"], config=config)
        assert command(folder, "git", "symbolic-ref", "HEAD").strip() == "refs/heads/req/a/name"
        assert (folder / "a" / "file").read_text() == "a"
    else:
        command(repo, jj.MR, "folder", "request", "a", "name", str(folder),
                "--paths", "a", "--json", "--actor", "codeteam-land")
        if verb == "need":
            assert command(folder, "git", "sparse-checkout", "list").splitlines() == ["a"]
            assert jj.widen_folder(folder, ["a", "b"], config=config) == ("b",)
            assert command(folder, "git", "sparse-checkout", "list").splitlines() == ["a", "b"]
            assert (folder / "b" / "file").read_text() == "b"
        else:
            # mr folder remove refuses a folder with no snapshot ref; in codeteam's flow the agent saved before.
            command(folder, jj.MR, "save", "nothing yet", "--json")
            jj.remove_folder(repo, "name", config=config)
            assert not folder.exists()
            assert str(folder) not in command(repo, "git", "worktree", "list", "--porcelain")


@pytest.fixture
def mr_folders(tmp_path, monkeypatch, mr_sandbox):
    config, command, mr, make_repo = mr_sandbox
    layer = load_jj("codeteam_mr_folder_contract")
    monkeypatch.setattr(layer, "JJ", str(tmp_path / "no-jj"))
    repo = make_repo("test", ("a", "b"), ("integration", "zone/a"))
    mr(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
       "--zone", "a=a", "--actor", "codeteam-land")
    return layer, repo, config, command, mr


@pytest.fixture
def joined_zone(mr_folders):
    layer, repo, config, git, mr = mr_folders
    zone, request = repo.parent / "zone", repo.parent / "request"
    mr(repo, "folder", "zone", "a", str(zone), "--actor", "codeteam-land")
    mr(repo, "folder", "request", "a", "r1", str(request), "--paths", "a", "--actor", "codeteam-land")
    (request / "a/joined").write_text("joined work\n")
    mr(request, "save", "joined work")
    mr(request, "join")
    return layer, repo, config, git, mr, zone, request


@pytest.mark.parametrize("revision", ["zone/a", "integration", ["zone/a", "zone/b"]],
                         ids=["zone", "integration", "landing-set"])
def test_mr_contract_add_zone_folder(mr_folders, revision):
    layer, repo, config, git, _ = mr_folders
    folder = repo.parent / "new-zone"
    if isinstance(revision, list):
        with pytest.raises(layer.JjError) as error:
            layer.add_zone_folder(repo, folder, "name", revision, ["a"], config=config)
        assert "add_zone_folder" in str(error.value)
        assert "landing sets wait for Mortar G6/G7" in str(error.value)
        assert not folder.exists()
    else:
        layer.add_zone_folder(repo, folder, "name", revision, ["ignored"], config=config)
        assert git(folder, "git", "branch", "--show-current") == revision
        assert git(folder, "git", "rev-parse", "HEAD") == git(repo, "git", "rev-parse", revision)
        assert (folder / "a/file").read_text() == "a"


@pytest.mark.parametrize("scenario", ["zone", "other-branch", "detached"])
def test_mr_contract_widen_folder(joined_zone, scenario):
    layer, repo, config, git, _, zone, _ = joined_zone
    if scenario == "zone":
        assert layer.widen_folder(zone, ["b"], config=config) == ()
        assert git(zone, "git", "rev-parse", "HEAD") == git(repo, "git", "rev-parse", "zone/a")
        assert (zone / "a/joined").read_text() == "joined work\n"
        assert git(zone, "git", "sparse-checkout", "list").splitlines() == ["a"]
    else:
        if scenario == "detached":
            git(repo, "git", "checkout", "--detach")
        before = git(repo, "git", "rev-parse", "HEAD")
        with pytest.raises(layer.JjError) as error:
            layer.widen_folder(repo, ["b"], config=config)
        assert str(repo) in str(error.value)
        assert git(repo, "git", "rev-parse", "HEAD") == before


@pytest.mark.parametrize("revision", ["zone/a", "integration"], ids=["own-zone", "other-revision"])
def test_mr_contract_put_folder_on(joined_zone, revision):
    layer, repo, config, git, _, zone, _ = joined_zone
    if revision == "zone/a":
        layer.put_folder_on(zone, revision, config=config)
        assert git(zone, "git", "rev-parse", "HEAD") == git(repo, "git", "rev-parse", "zone/a")
        assert (zone / "a/joined").read_text() == "joined work\n"
    else:
        before = git(zone, "git", "rev-parse", "HEAD")
        with pytest.raises(layer.JjError) as error:
            layer.put_folder_on(zone, revision, config=config)
        assert str(zone) in str(error.value)
        assert revision in str(error.value)
        assert git(zone, "git", "rev-parse", "HEAD") == before


@pytest.mark.parametrize("expected", [("a",)])
def test_mr_contract_sparse_list(joined_zone, expected):
    layer, _, config, _, _, zone, _ = joined_zone
    assert layer.sparse_list(zone, config=config) == expected


@pytest.mark.parametrize("zones", [["zone/a", "zone/b"]], ids=["landing-set"])
def test_mr_contract_add_request_folder(mr_folders, zones):
    layer, repo, config, git, _ = mr_folders
    folder = repo.parent / "new-request"
    before = git(repo, "git", "worktree", "list", "--porcelain")
    with pytest.raises(layer.JjError) as error:
        layer.add_request_folder(repo, repo.parent / "zone", folder, "r1", zones, ["a"], config=config)
    assert "add_request_folder" in str(error.value)
    assert "landing sets wait for Mortar G6/G7" in str(error.value)
    assert not folder.exists()
    assert git(repo, "git", "worktree", "list", "--porcelain") == before


@pytest.mark.parametrize("source", ["some-source"])
def test_mr_contract_join(joined_zone, source):
    layer, repo, config, git, _, _, request = joined_zone
    before = git(repo, "git", "rev-parse", "zone/a")
    with pytest.raises(layer.JjError) as error:
        layer.join(repo, request, "@-", "zone/a", config=config, source=source)
    assert "landing sets wait for Mortar G6/G7" in str(error.value)
    assert git(repo, "git", "rev-parse", "zone/a") == before


@pytest.mark.parametrize("name", ["unknown"])
def test_mr_contract_remove_folder(joined_zone, name):
    layer, repo, config, git, _, zone, request = joined_zone
    before = git(repo, "git", "worktree", "list", "--porcelain")
    assert layer.remove_folder(repo, name, config=config) is None
    assert git(repo, "git", "worktree", "list", "--porcelain") == before
    assert zone.is_dir() and request.is_dir()


@pytest.mark.parametrize("floor, expected", [
    ("9000000000000000", ['"outcome":"refused"', "under the floor"]),
], ids=["floor-refusal"])
def test_mr_failure_message_carries_answer(mr_folders, floor, expected):
    _, repo, _, _, mr = mr_folders
    mr(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
       "--zone", "a=a", "--floor-bytes", floor, "--replace", "--actor", "codeteam-land")
    with pytest.raises(subprocess.CalledProcessError) as error:
        mr(repo, "folder", "zone", "a", str(repo.parent / "zone"), "--actor", "codeteam-land")
    for text in expected:
        assert text in str(error.value)
