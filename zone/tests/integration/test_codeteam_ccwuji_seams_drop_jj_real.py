"""Removing a real jj workspace does not remove unsaved work."""
import subprocess

import pytest

import codeteam_jj as layer


@pytest.mark.parametrize("dirty", [True, False], ids=["dirty", "clean"])
def test_drop_jj_folder(jj_sandbox, dirty):
    repo = jj_sandbox
    config = repo.parent / "jj.toml"
    folder = repo.parent / "workspace"
    def run(cwd, *args):
        return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout
    run(repo, layer.JJ, "git", "init", "--colocate")
    run(repo, layer.JJ, "workspace", "add", str(folder), "--name", "work")
    if dirty:
        (folder / "unsaved").write_text("work\n")
        with pytest.raises(layer.JjError) as caught:
            layer.drop_jj_folder(repo, folder, config=config)
        assert str(folder) in str(caught.value)
        assert folder.exists()
        assert "work" in run(repo, layer.JJ, "workspace", "list")
    else:
        assert layer.drop_jj_folder(repo, folder, config=config) is None
        assert not folder.exists()
        assert "work:" not in run(repo, layer.JJ, "workspace", "list")
        assert str(folder) not in run(repo, "git", "worktree", "list", "--porcelain")
        assert repo.exists()
