# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.runtime.worktrees import Worktrees


@pytest.mark.parametrize("manifest,branch,repo,refused", [
    pytest.param({"land": {"enabled": True}}, "integration", "/repo", True, id="integration"),
    pytest.param({"land": {"enabled": True}}, "landing", "/repo", False, id="landing-branch"),
    pytest.param({"land": {"enabled": True, "landing": "release-custom"}}, "release-custom", "/repo", False,
                 id="custom-landing-branch"),
    pytest.param({}, "integration", "/repo", False, id="non-landing"),
    pytest.param({"land": {"enabled": True}}, "lane/x", "/repo", False, id="lane"),
    pytest.param({"land": {"enabled": True}}, "integration", "/pin", False, id="pin"),
])
def test_refuse_landing_checkout(manifest, branch, repo, refused):
    t = SimpleNamespace(repo=Path("/repo"), integration="integration", m=manifest)
    module = Worktrees(SimpleNamespace())
    if refused:
        with pytest.raises(SystemExit) as exc:
            module.refuse_landing_checkout(t, branch, Path(repo))
        assert branch in str(exc.value.code)
        assert "codeteam-land" in str(exc.value.code)
    else:
        assert module.refuse_landing_checkout(t, branch, Path(repo)) is None
