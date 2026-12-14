import importlib.util
from pathlib import Path

import pytest

import codeteam_jj as layer


def test_publish_refuses_when_origin_moved(tmp_path, ccwuji_sandbox):
    spec = importlib.util.spec_from_file_location(
        "codeteam_ccwuji_landing_wuji", Path(__file__).resolve().with_name("test_codeteam_ccwuji_landing_wuji.py")
    )
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    repo, request, git, ccwuji = helper.wuji(tmp_path, ccwuji_sandbox)
    ccwuji(request, "join")
    squash = ccwuji(repo, "squash", "a", "--message=review a", "--actor", "test")
    ccwuji(repo, "land", squash["commit"], "--actor", "test")
    expected = git(repo, "git", "rev-parse", "main")

    other = repo.parent / "other"
    git(repo.parent, "git", "clone", "--branch", "main", str(repo.parent / "remote.git"), str(other))
    git(other, "git", "config", "user.name", "Other")
    git(other, "git", "config", "user.email", "other@example.invalid")
    (other / "origin-moved").write_text("origin moved\n")
    git(other, "git", "add", "origin-moved")
    git(other, "git", "commit", "-m", "move origin")
    git(other, "git", "push", "origin", "main")
    moved = git(other, "git", "rev-parse", "HEAD")

    with pytest.raises(layer.JjError) as error:
        layer.publish(repo, "main", "integration", expected)
    integration = git(repo, "git", "rev-parse", "integration")
    remote_main = git(repo, "git", "--git-dir", str(repo.parent / "remote.git"), "rev-parse", "main")
    assert integration == moved
    assert remote_main == moved
    assert git(repo, "git", "rev-parse", "refs/wuji/squash/a") == squash["commit"]
    assert isinstance(error.value, layer.PublishRefused), f"integration={integration} origin={moved}"
    assert error.value.base == "main"
    assert error.value.expected == expected
    assert git(repo, "git", "rev-parse", "main") == moved
    assert error.value.position == moved
