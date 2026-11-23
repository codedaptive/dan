from pathlib import Path
import subprocess

import pytest

from test_codeteam_jj import load_jj


@pytest.mark.parametrize("verb", ["request", "need", "remove"])
def test_mr_folder_verbs(tmp_path, monkeypatch, verb):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "mr"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    repo, folder = tmp_path / "repo", tmp_path / "request"
    repo.mkdir()
    config = tmp_path / "jj.toml"
    config.write_text('[user]\nname = "test"\n')

    def command(cwd, *args):
        return subprocess.run(args, cwd=cwd, text=True, capture_output=True, check=True).stdout

    command(repo, "git", "init", "-q", "-b", "main")
    command(repo, "git", "config", "user.name", "test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    for path in ("a", "b"):
        (repo / path).mkdir()
        (repo / path / "file").write_text(path)
    command(repo, "git", "add", ".")
    command(repo, "git", "commit", "-qm", "base")
    command(repo, "git", "branch", "integration")
    command(repo, "git", "branch", "zone/a")
    command(repo, "/Users/bob/.local/bin/mr", "init", "--origin", "main", "--integration", "integration",
            "--remote", "origin", "--zone", "a=a", "--json", "--actor", "codeteam-land")
    jj = load_jj("codeteam_mr_real_folders")
    if verb == "request":
        jj.add_request_folder(repo, tmp_path / "zone", folder, "name", "zone/a", ["a"], config=config)
        assert command(folder, "git", "symbolic-ref", "HEAD").strip() == "refs/heads/req/a/name"
        assert (folder / "a" / "file").read_text() == "a"
    else:
        command(repo, "/Users/bob/.local/bin/mr", "folder", "request", "a", "name", str(folder),
                "--paths", "a", "--json", "--actor", "codeteam-land")
        if verb == "need":
            assert command(folder, "git", "sparse-checkout", "list").splitlines() == ["a"]
            assert jj.widen_folder(folder, ["a", "b"], config=config) == ("b",)
            assert command(folder, "git", "sparse-checkout", "list").splitlines() == ["a", "b"]
            assert (folder / "b" / "file").read_text() == "b"
        else:
            # mr folder remove refuses a folder with no snapshot ref; in codeteam's flow the agent saved before.
            command(folder, "/Users/bob/.local/bin/mr", "save", "nothing yet", "--json")
            jj.remove_folder(repo, "name", config=config)
            assert not folder.exists()
            assert str(folder) not in command(repo, "git", "worktree", "list", "--porcelain")


@pytest.fixture
def mr_folders(tmp_path, monkeypatch):
    for name, path in (("XDG_CONFIG_HOME", "config"), ("XDG_STATE_HOME", "state"),
                       ("XDG_CACHE_HOME", "cache")):
        monkeypatch.setenv(name, str(tmp_path / path))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "mr"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    layer = load_jj("codeteam_mr_folder_contract")
    monkeypatch.setattr(layer, "JJ", str(tmp_path / "no-jj"))
    repo = tmp_path / "repo"
    repo.mkdir()
    config = tmp_path / "jj.toml"
    config.write_text('[user]\nname = "test"\n')

    def command(cwd, *args):
        return subprocess.run(args, cwd=cwd, text=True, capture_output=True, check=True).stdout.strip()

    def mr(cwd, *args):
        return command(cwd, str(Path.home() / ".local/bin/mr"), *args, "--json")

    command(repo, "git", "init", "-q", "-b", "main")
    command(repo, "git", "config", "user.name", "test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    for path in ("a", "b"):
        (repo / path).mkdir()
        (repo / path / "file").write_text(path)
    command(repo, "git", "add", ".")
    command(repo, "git", "commit", "-qm", "base")
    for branch in ("integration", "zone/a"):
        command(repo, "git", "branch", branch)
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


@pytest.mark.parametrize("scenario", ["zone", "request", "other-branch", "detached"])
def test_mr_contract_widen_folder(joined_zone, scenario):
    layer, repo, config, git, mr, zone, request = joined_zone
    if scenario == "zone":
        (zone / ".jj").mkdir()
        assert layer.widen_folder(zone, ["b"], config=config) == ()
        assert git(zone, "git", "rev-parse", "HEAD") == git(repo, "git", "rev-parse", "zone/a")
        assert (zone / "a/joined").read_text() == "joined work\n"
        assert git(zone, "git", "sparse-checkout", "list").splitlines() == ["a"]
    elif scenario == "request":
        (request / ".jj").mkdir()
        assert layer.widen_folder(request, ["a", "b"], config=config) == ("b",)
        assert git(request, "git", "sparse-checkout", "list").splitlines() == ["a", "b"]
        assert (request / "b/file").read_text() == "b"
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
    assert "join" in str(error.value).replace(str(repo.parent), "")
    assert "landing sets wait for Mortar G6/G7" in str(error.value)
    assert git(repo, "git", "rev-parse", "zone/a") == before


@pytest.mark.parametrize("name", ["unknown"])
def test_mr_contract_remove_folder(joined_zone, name):
    layer, repo, config, git, _, zone, request = joined_zone
    before = git(repo, "git", "worktree", "list", "--porcelain")
    assert layer.remove_folder(repo, name, config=config) is None
    assert git(repo, "git", "worktree", "list", "--porcelain") == before
    assert zone.is_dir() and request.is_dir()
