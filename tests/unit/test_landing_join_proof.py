# codechi:test zit
from landing_cases import case  # noqa: F401


def test_join_proves_each_moved_tree_before_join(case, monkeypatch):
    from contextlib import nullcontext
    from types import SimpleNamespace

    from dan.landing.folders import join

    ports, team = case
    rec = {"wo": "R", "zone": "app", "bookmark": "zone/app", "tree": str(team.repo)}
    tips = {"zone/app": "base", "HEAD": "request"}
    ports.history.zit_lock = lambda *_: nullcontext()
    ports.join_base = lambda base: {}
    ports.not_joined = lambda *_: False
    monkeypatch.setattr(join, "_join_view", lambda *_: ([], ["app"], None))

    def git(p, tree, op, *args, **kwargs):
        if op == "merge-base":
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        return SimpleNamespace(returncode=0, stdout=tips[args[0]])

    monkeypatch.setattr(join, "git", git)
    monkeypatch.setattr(join, "carry_tool_check", lambda *_: True)

    def move(*args, **kwargs):
        assert ports.jin.calls[-1][:4] == ("prove", team.repo, "zut", tips["zone/app"])
        if tips["zone/app"] == "base":
            tips["zone/app"] = "next"
            return SimpleNamespace(status="moved", conflicts={})
        return SimpleNamespace(status="joined", conflicts={})

    ports.history.join = move
    assert join._join_under_locks(ports, team, rec, {}).status == "joined"
    assert [call[3] for call in ports.jin.calls] == ["base", "next"]
    assert rec["rebases"] == 1
