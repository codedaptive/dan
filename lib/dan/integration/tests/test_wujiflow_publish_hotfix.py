# codechi:test zut
import pytest

from dan.model.errors import PublishRefused, WujiRefused


@pytest.mark.parametrize("scenario", [
    "published", "published-no-push", "base-moved-before", "origin-moved",
])
def test_publish_hotfix(flow, tmp_path, scenario):
    git = flow.git
    base = git.commit(tmp_path, "base", allow_empty=True)
    target = git.commit(tmp_path, "hotfix", allow_empty=True)
    git.create_branch(tmp_path, "hotfix", target)
    moved = git.commit(tmp_path, "other", allow_empty=True)
    git.update_ref(tmp_path, "refs/heads/main", moved if scenario == "base-moved-before" else base)
    if scenario == "published-no-push":
        git.set_config(tmp_path, "codeteam.publishPush", "false")

    class Wuji:
        def __init__(self):
            self.calls = []

        def publish_hotfix(self, repo, commit, *, actor, push=True):
            self.calls.append((repo, commit, actor, push))
            git.update_ref(repo, "refs/heads/main", moved if scenario == "origin-moved" else commit)
            if scenario == "origin-moved":
                raise WujiRefused({"verb": "publish-hotfix", "ok": False, "outcome": "origin-moved"})
            return {"verb": "publish-hotfix", "ok": True, "outcome": "published", "origin": commit,
                    "pushed": push, "integration_followed": True}

    flow.wuji = Wuji()
    if scenario in ("base-moved-before", "origin-moved"):
        with pytest.raises(PublishRefused) as error:
            flow.publish_hotfix(tmp_path, "main", "hotfix", base, actor="hotfix-actor")
        assert (error.value.base, error.value.expected, error.value.position) == ("main", base, moved)
        assert git.revision(tmp_path, "main") == moved
    else:
        assert flow.publish_hotfix(tmp_path, "main", "hotfix", base, actor="hotfix-actor") == target
        assert git.revision(tmp_path, "main") == target
    assert flow.wuji.calls == ([] if scenario == "base-moved-before" else [
        (tmp_path, target, "hotfix-actor", scenario != "published-no-push")
    ])
