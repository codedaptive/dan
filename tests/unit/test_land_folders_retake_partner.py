from unittest.mock import Mock

import pytest

from dan.fakes.team import RequestTeam
from dan.landing.folders.retake_partner import retake_partner
from dan.testing.landing_folders import folder_case


def test_retake_partner_pins_original_base_and_own_commits_before_release():
    ports = folder_case()
    team = RequestTeam(ports)
    repo = str(team.repo)
    git = ports.git_history
    store = git.init(repo)
    base = git.commit_tree(repo, store.store_tree({}), (), "base")
    app = git.commit_tree(repo, store.store_tree({"app/base": b"base"}), (base,), "app side")
    own1 = git.commit_tree(repo, store.store_tree({"app/base": b"base", "app/one": b"one"}), (app,), "own one")
    own2 = git.commit_tree(repo, store.store_tree({"app/base": b"base", "app/one": b"one", "app/two": b"two"}),
                           (own1,), "own two")
    old_web = git.commit_tree(repo, store.store_tree({"web/old": b"old"}), (base,), "old web")
    new_web = git.commit_tree(repo, store.store_tree({"web/new": b"new"}), (base,), "new web")
    tip = git.commit_tree(repo, store.store_tree({"app/base": b"base", "app/one": b"one", "app/two": b"two",
                                                 "web/old": b"old"}), (own2, old_web), "held merge")
    store.refs.update({"refs/heads/main": tip, "refs/heads/zone/app": app, "refs/heads/zone/web": new_web})
    rec = {"wo": "R", "tree": repo, "bookmark": "zone/app", "base": base, "zone_boundary": app}
    team.save_wo(rec)
    ports.history.release_folder = Mock(side_effect=RuntimeError("release interrupted"))
    status = {"partners": [{"zone": "app", "tip": app}, {"zone": "web", "tip": old_web}]}

    with pytest.raises(RuntimeError, match="release interrupted"):
        retake_partner(ports, team, rec, ["web"], status)

    pin = team.wo("R")["retake"]
    assert pin["tip"] == tip
    assert pin["base"] == base
    assert pin["zone_boundary"] == app
    assert pin["commits"] == [own2, own1]
    assert pin["held"] == [app, old_web]
