# codechi:test zit
"""_lead_paths finds a branch flow v5 work order tree, <root>/wo/<lane>/<wo>, from the id a ledger row names: the work
order's name as written or a bare agent id (Orc-Aimodel #4472, D512). Patrol's SERIAL said '0 lead running' for
aimodel research's two live leads while their rows named no path codeteam could find. A ZUT: an in-memory folder holds the
trees, and the Team is a stand-in with root, repo and lane_dir.
"""

from types import SimpleNamespace


def team(tmp_path, root=True):
    return SimpleNamespace(root=tmp_path / "team" if root else None, repo=tmp_path / "repo",
                           lane_dir=lambda n: tmp_path / "team" / "workcrews" / n)


def tree(runtime_session, tmp_path, *parts):
    p = tmp_path.joinpath(*parts)
    runtime_session.ports.files.ensure_folder(p)
    return p


def test_bare_agent_id_finds_the_lanes_work_order_tree(runtime_session, tmp_path):
    wo = tree(runtime_session, tmp_path, "team", "wo", "research", "agent-a53a39d9294aa4b25")
    assert runtime_session._lead_paths(team(tmp_path), "research", ["a53a39d9294aa4b25"]) == [wo]
    assert runtime_session._lead_paths(team(tmp_path), "research", ["agent-a53a39d9294aa4b25"]) == [wo]


def test_work_order_name_finds_its_tree(runtime_session, tmp_path):
    wo = tree(runtime_session, tmp_path, "team", "wo", "research", "ort-gpu-placement")
    assert runtime_session._lead_paths(team(tmp_path), "research", ["ort-gpu-placement"]) == [wo]


def test_another_lanes_work_order_is_not_this_lanes_lead(runtime_session, tmp_path):
    tree(runtime_session, tmp_path, "team", "wo", "training", "agent-a53a39d9294aa4b25")
    assert runtime_session._lead_paths(team(tmp_path), "research", ["agent-a53a39d9294aa4b25"]) == []


def test_requests_folder_comes_before_the_work_order_tree(runtime_session, tmp_path):
    req = tree(runtime_session, tmp_path, "team", "workcrews", "research", "requests", "agent-x1")
    tree(runtime_session, tmp_path, "team", "wo", "research", "agent-x1")
    assert runtime_session._lead_paths(team(tmp_path), "research", ["x1"]) == [req]


def test_a_full_path_and_the_store_still_resolve(runtime_session, tmp_path):
    full = tree(runtime_session, tmp_path, "elsewhere", "agent-p")
    store = tree(runtime_session, tmp_path, "repo", ".claude", "worktrees", "agent-s")
    assert runtime_session._lead_paths(team(tmp_path), "research", [str(full), "s"]) == [full, store]


def test_a_team_without_root_skips_the_work_order_lookup(runtime_session, tmp_path):
    tree(runtime_session, tmp_path, "team", "wo", "research", "agent-z")
    assert runtime_session._lead_paths(team(tmp_path, root=False), "research", ["z"]) == []
