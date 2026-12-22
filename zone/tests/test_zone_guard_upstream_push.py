# codechi:test zut
import pytest

from dan.hooks.zone_guard.upstream_push import upstream_push


FORK = {"remote": "fork", "url": "https://github.com/codedaptive/codegraph-hub.git"}
BASE = [("remote.fork.url", FORK["url"]),
        ("remote.upstream.url", "https://github.com/colbymchenry/codegraph.git")]


@pytest.mark.parametrize("rest,config,expected", [
    pytest.param(["fork", "main"], BASE, True, id="fork-main"),
    pytest.param(["-u", "fork", "feature"], BASE, True, id="set-upstream"),
    pytest.param(["fork", "HEAD:feature", "--force-with-lease"], BASE, True, id="lease"),
    pytest.param([], BASE, False, id="bare"),
    pytest.param(["upstream", "main"], BASE, False, id="upstream"),
    pytest.param(["https://github.com/colbymchenry/codegraph.git", "main"], BASE, False, id="url"),
    pytest.param(["--all", "fork"], BASE, False, id="all"),
    pytest.param(["--mirror", "fork"], BASE, False, id="mirror"),
    pytest.param(["--tags", "fork"], BASE, False, id="tags"),
    pytest.param(["--repo=fork"], BASE, False, id="repo-equals"),
    pytest.param(["--repo", "fork", "main"], BASE, False, id="repo-value"),
    pytest.param(["--receive-pack=x", "fork", "main"], BASE, False, id="receive-pack"),
    pytest.param(["--exec=x", "fork", "main"], BASE, False, id="exec"),
    pytest.param(["-o", "fork", "upstream", "main"], BASE, False, id="option-value"),
    pytest.param(["fork", "main"], BASE + [("remote.fork.pushurl", "elsewhere")], False, id="pushurl"),
    pytest.param(["fork", "main"], BASE + [("url.X.insteadof", "prefix")], False, id="insteadof"),
    pytest.param(["fork", "main"], BASE + [("url.X.pushinsteadof", "prefix")], False, id="pushinsteadof"),
    pytest.param(["fork", "main"], BASE + [("remote.pushdefault", "fork")], False, id="pushdefault"),
    pytest.param(["fork", "main"], BASE + [("branch.main.pushremote", "fork")], False, id="pushremote"),
    pytest.param(["fork", "main"], [("remote.fork.url", "different")], False, id="wrong-url"),
    pytest.param(["fork", "main"], [BASE[1]], False, id="missing-url"),
    pytest.param(["fork", "main"], BASE + [("remote.fork.url", FORK["url"])], False, id="duplicate-url"),
])
def test_upstream_push(rest, config, expected):
    assert upstream_push(rest, FORK, config) is expected
