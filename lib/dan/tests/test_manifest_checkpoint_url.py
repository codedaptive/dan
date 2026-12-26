# codechi:test zit
import os
import subprocess

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.git import GitAdapter
from dan.adapters.proc import ProcAdapter
from dan.manifest.checkpoint_remote import checkpoint_remote
from dan.manifest.checkpoint_url import checkpoint_url
from dan.manifest.runtime import runtime_settings


@pytest.mark.parametrize("url,expected", [
    pytest.param("/srv/repos/x.git", False, id="local-path-url"),
    pytest.param("file:///srv/repos/x.git", False, id="file-url"),
    pytest.param("https://example.com/x.git", True, id="https-url"),
    pytest.param("git@example.com:x.git", True, id="scp-url"),
])
def test_save_push_from_checkpoint_url(tmp_path, url, expected):
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "remote", "add", "mirror", url], check=True)
    git = GitAdapter(ProcAdapter(), LocalFiles(), env=dict(os.environ))
    manifest = {"heads_remote": "mirror", "v2": {"save_push": True}}
    assert runtime_settings(
        manifest["v2"], "1h", checkpoint_remote=checkpoint_remote(manifest),
        checkpoint_url=checkpoint_url(git, str(repo), manifest),
    )["save_push"] is expected
