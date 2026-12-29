import pytest

from dan.fakes.team import RequestTeam
from dan.landing.folders.check_retake import check_retake
from dan.testing.landing_folders import folder_case


def test_check_retake_refuses_unrelated_replay_commit(capsys):
    ports = folder_case()
    team = RequestTeam(ports)
    repo = str(team.repo)
    git = ports.git_history
    store = git.init(repo)
    base = git.commit_tree(repo, store.store_tree({}), (), "base")
    original = git.commit_tree(repo, store.store_tree({"app/own.py": b"original\n"}), (base,), "own")
    replacement = git.commit_tree(repo, store.store_tree({"web/partner.py": b"replacement\n"}), (base,), "partner")
    replay = git.commit_tree(repo, store.store_tree({"app/own.py": b"original\n", "web/partner.py": b"replacement\n"}),
                             (replacement,), "replayed own")
    extra = git.commit_tree(repo, store.store_tree({"app/own.py": b"original\n", "web/partner.py": b"replacement\n",
                                                    "app/extra.py": b"unrelated\n"}), (replay,), "extra")
    store.refs.update({"refs/heads/main": extra, "refs/heads/zone/app": base,
                       "refs/heads/zone/web": replacement})
    pin = {"tip": original, "base": base, "zone_boundary": base, "merge_parents": [],
           "commits": [original], "held": []}
    rec = {"wo": "R", "tree": repo, "bookmark": "zone/app", "base": base, "retake": pin}
    team.save_wo(rec)

    with pytest.raises(SystemExit) as failure:
        check_retake(ports, team, rec, pin, ["web"])

    assert failure.value.code == 3
    assert "app/extra.py" in capsys.readouterr().err
    assert team.wo("R")["retake"] == pin
