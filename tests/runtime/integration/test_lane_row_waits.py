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


@pytest.mark.parametrize("stage, trees, expected", [
    ("lead abc123", "-", [("abc123", "handed back")]),
], ids=["stage-only"])
def test_lane_states_stage_lead(runtime_session, team, tmp_path, watch_transcript, stage, trees, expected):
    files = runtime_session.ports.files
    team.repo_name, team.target, team.repo = "repo", "main", tmp_path / "repo"
    lane = tmp_path / "repo-main-lane"
    files.ensure_folder(lane)
    files.write_text(lane / ".ledger.md", f"r · {stage} · {trees}\n")
    watch_transcript.build("handback", files=files)
    files.write_text(watch_transcript.path.with_name("agent-abc123.jsonl"), files.read_text(watch_transcript.path))
    files.write_text(runtime_session.registry_file(team), json.dumps({
        "lane": {"transcript": str(watch_transcript.path.parent.parent.with_suffix(".jsonl"))}
    }))
    states = runtime_session.lane_states(team, "lane", {}, 2_000_000_000)[5]
    assert [(lead[0], lead[1]) for lead in states["r"]] == expected
