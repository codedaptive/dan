"""A real jj commit uses the repository identity from codeteam-land's team config."""

import importlib
from pathlib import Path
import sys

import pytest

setup = importlib.import_module("land-v55-setup")


def test_request_folder_commit_uses_repo_git_identity(tmp_path):
    cut = setup.cut_request(
        tmp_path, {"app/file.txt": "seed\n"}, ("Example Author", "author@example.test"),
        'base = "main"\nintegration = "integration"\n'
        '[[lanes]]\nname = "app"\npath = "app"\nowns = ["app"]\n'
        '[land]\nv55 = true\ncheck = ""\ngates = ""\nnotify = "true"\nseed_index = false\n',
        "app", "identity")
    cut.env["JJ_CONFIG"] = setup.run_ok([setup.LAND, cut.manifest, "jj-config"], cut.repo, cut.env)
    (cut.folder / "app" / "file.txt").write_text("changed\n")
    jj = Path("/opt/homebrew/bin/jj")
    setup.run_ok([jj, "commit", "-m", "request change"], cut.folder, cut.env)
    author = setup.run_ok([jj, "log", "-r", "@-", "--no-graph", "-T",
                           'author.name() ++ "|" ++ author.email()'], cut.folder, cut.env)
    assert author == "Example Author|author@example.test"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
