# codechi:test zit
import json

import pytest


@pytest.mark.parametrize("stage, expected_parked", [
    ("waits for X", 0),
    ("waiting f9", 0),
    ("blocked-guard", 0),
    ("held", 0),
    ("handed-back", 0),
    ("accepted", 0),
    ("Blocked: walls", 0),
    ("blockedx", 1),
    ("lead-started", 1),
])
def test_lane_states_non_landing_waits(runtime_session, team, tmp_path, stage, expected_parked):
    team.repo_name, team.target, team.repo = "repo", "main", tmp_path / "repo"
    lane = tmp_path / "repo-main-lane"
    runtime_session.ports.files.ensure_folder(lane)
    runtime_session.ports.files.write_text(lane / ".ledger.md", f"request · {stage} · -\n")
    _, _, _, parked, _, _ = runtime_session.lane_states(team, "lane", {}, 2_000_000_000)
    assert parked == expected_parked


@pytest.mark.parametrize("stage, trees, transcript_found, order_age_s, expected, expected_active, expected_parked", [
    ("lead abc123", "-", True, None, [("abc123", "handed back")], [], 0),
    ("lead abc123", "-", False, None, [], [], 1),
    ("lead abc123", "-", False, 3600, [], ["r"], 0),
    ("lead abc123", "-", False, 172800, [], [], 1),
    ("lead abc123", "/gone/tree", False, None, [], [], 1),
    ("lead abc123", "{tmp}/tree", False, None, [("abc123", "not found")], ["r"], 0),
], ids=["stage-only", "stage-only-not-found", "stage-only-not-found-young", "stage-only-not-found-two-days",
        "stage-only-tree-gone-not-found", "stage-only-tree-exists-not-found"])
def test_lane_states_stage_lead(runtime_session, team, tmp_path, watch_transcript, stage, trees,
                                transcript_found, order_age_s, expected, expected_active, expected_parked):
    files = runtime_session.ports.files
    team.repo_name, team.target, team.repo = "repo", "main", tmp_path / "repo"
    lane = tmp_path / "repo-main-lane"
    files.ensure_folder(lane)
    files.ensure_folder(tmp_path / "tree")
    files.write_text(lane / ".ledger.md", f"r · {stage} · {trees.format(tmp=tmp_path)}\n")
    watch_transcript.build("handback", files=files)
    if transcript_found:
        files.write_text(watch_transcript.path.with_name("agent-abc123.jsonl"), files.read_text(watch_transcript.path))
    files.write_text(runtime_session.registry_file(team), json.dumps({
        "lane": {"transcript": str(watch_transcript.path.parent.parent.with_suffix(".jsonl"))}
    }))
    now = 2_000_000_000
    if order_age_s is not None:
        order = team.ledger("lane") / "orders" / "r.md"
        files.ensure_folder(order.parent)
        files.write_text(order, "")
        files.set_times_ns(order, (now - order_age_s) * 10**9, (now - order_age_s) * 10**9)
    _, active, dead, parked, _, states = runtime_session.lane_states(team, "lane", {}, now)
    assert [(lead[0], lead[1]) for lead in states["r"]] == expected
    assert active == expected_active
    assert dead == []
    assert parked == expected_parked
