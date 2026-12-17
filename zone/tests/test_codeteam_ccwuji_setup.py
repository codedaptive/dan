# codechi:test zit
"""Repository creation, guard conflicts and the evidence rules seen by a new team."""

import pytest
from dan.model.errors import JjError
from dan.testing.wujiflow import history_store, joined_request


@pytest.mark.parametrize("foreign_hook", [False, True])
def test_setup_repo(flow, tmp_path, foreign_hook):
    flow.wuji = history_store(flow.git, tmp_path, {"a/file": "base\n"})
    files, state = flow.files, tmp_path / ".git"
    exclude = state / "info/exclude"
    files.ensure_folder(exclude.parent)
    files.write_text(exclude, "existing\n")
    hooks = state / "hooks"
    files.ensure_folder(hooks)
    before = set(files.walk_files(hooks))
    if foreign_hook:
        for name in ("pre-push", "reference-transaction"):
            files.write_text(hooks / name, "#!/bin/sh\nexit 0\n", mode=0o755)
    options = {"base": "main", "integration": "integration", "zones": {"a": ["a"]}}
    if foreign_hook:
        with pytest.raises(JjError) as caught:
            flow.setup_repo(tmp_path, **options)
        assert any(name in str(caught.value) for name in ("pre-push", "reference-transaction"))
        assert caught.value.answer is not None
        assert files.read_text(exclude) == "existing\n"
    else:
        assert flow.setup_repo(tmp_path, **options) is True
        assert files.info(state / "wuji/config.json").is_file
        assert any(files.info(path).is_file and files.executable(path) for path in set(files.walk_files(hooks)) - before)
        assert flow.setup_repo(tmp_path, **options) is False
        assert files.read_text(exclude).splitlines() == ["existing", "/.test-record*"]


def test_publish_after_adding_jin(flow, tmp_path):
    git = flow.git
    wuji = flow.wuji = history_store(git, tmp_path, {"a/file": "base\n"}, remote=False)
    assert flow.setup_repo(tmp_path, base="main", integration="integration", zones={"a": ["a"]},
                           root_files=("jin.toml",), runs_ccjin=False) is True
    assert "jin.toml" not in git.working(tmp_path).files
    text = '[checks.example]\ncommand = "true"\n'
    joined_request(wuji, tmp_path, "r1", "jin.toml", text)
    squash = wuji.squash(tmp_path, "a", "add jin")
    wuji.add_evidence(tmp_path, "approval", squash["commit"])
    wuji.land(tmp_path, squash["commit"])
    tip = git.resolve(tmp_path, "integration")
    assert git.blob(tmp_path, "integration:jin.toml") == text.encode()
    wuji.add_evidence(tmp_path, "ccjin-proven", tip)
    wuji.publish(tmp_path, push=False)
    assert git.resolve(tmp_path, "main") == tip
    assert git.resolve(tmp_path, "integration") == tip
