"""G7 commits its receipts in the integration folder under ccwuji."""
import importlib
import os

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_g7_ccjin_ccwuji", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


def test_commit_g7_receipts_ccwuji(ccwuji_sandbox, tmp_path, monkeypatch, capsys):
    cfg, command, _, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ["app"], ["integration"])
    monkeypatch.chdir(repo)
    folder = tmp_path / "integration"
    command(repo, "git", "worktree", "add", str(folder), "integration")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        '[land]\nhistory = "ccwuji"\nv55 = true\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest)
    cl.hold_receipts(team, {"validation/jin/held.json": b"held\n"})
    (folder / "validation/jin").mkdir(parents=True)
    (folder / "validation/jin/new.json").write_bytes(b"new\n")
    (folder / "app/file").write_text("outside\n")
    captured = {}

    def commit_files(path, paths, message, **kwargs):
        captured.update(folder=path, paths=set(paths), message=message,
                        contents={name: (path / name).read_bytes() for name in paths})
        return "g7-commit"

    monkeypatch.setattr(cl.codeteam_jj, "commit_files", commit_files)
    cl.commit_g7_receipts(team, {"change_id": "change"}, folder, cfg)
    assert captured == {"folder": folder, "paths": {"validation/jin/new.json", "validation/jin/held.json"},
                        "message": "receipts: G7", "contents": {"validation/jin/new.json": b"new\n",
                                                                   "validation/jin/held.json": b"held\n"}}
    assert "land-verdict: left out of the receipts commit: app/file" in capsys.readouterr().out
