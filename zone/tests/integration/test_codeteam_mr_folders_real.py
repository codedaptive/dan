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
