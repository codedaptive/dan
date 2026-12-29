# codechi:test zut
import json
import shlex
from unittest.mock import Mock

import pytest

from dan.model.model_refused import ModelRefused
from dan.team.team import Team


@pytest.mark.parametrize("case", ["fresh", "resume", "refused", "claude-override"])
def test_write_launch_script_codex(tmp_path, team_inputs, case):
    team = Team(*team_inputs(
        tmp_path, env={"HOME": str(tmp_path)},
        manifest={"harness": "codex", "codex_model": "gpt-5.4", "effort": "high"},
        assistants={"writer": {"harness": "claude"}},
        record={"exists": True, "harness": {"codex": True, "claude_code": True}},
    ))
    files = team.ports.files
    seats = team.ports.seats
    seats.codex_bin = str(tmp_path / "installed" / "codex")
    snapshot = str(tmp_path / "checked-profile.toml")
    seats.snapshot = Mock(return_value=snapshot)
    seats.policy = str(tmp_path / "host-policy.toml")
    seats.team_config = str(tmp_path / "team-config.toml")
    refusal = ModelRefused("launch refused", model="gpt-5.4", source="profile")
    seats.check_codex_launch = Mock(side_effect=refusal if case == "refused" else None)
    key = "writer" if case == "claude-override" else "orc"
    seat = team.session(key)
    target = seats.launch_target(team.team_json(), key)
    if case == "resume":
        files.ensure_folder(target.session_dir)
        files.write_text(target.session_dir / ".thread.json", json.dumps({
            "thread_id": "thread-123", "rollout": str(tmp_path / "rollout.jsonl")
        }))
    script = team.dir / "launch" / f"{key}.sh"
    if case == "refused":
        with pytest.raises(ModelRefused):
            team.write_launch_script(seat, mail="private mail")
        assert not files.exists(script)
        return

    path, _ = team.write_launch_script(seat, mail="private mail")
    assert path == script
    text = files.read_text(path)
    argv = shlex.split(text[text.index("\nexec ") + 1:])
    if case == "claude-override":
        assert argv[1] == target.claude_bin
        assert "private mail" in argv[-1]
        seats.check_codex_launch.assert_not_called()
        return

    seats.check_codex_launch.assert_called_once()
    assert seats.check_codex_launch.call_args.kwargs == {
        "snapshot": snapshot, "policy": seats.policy, "team_config": seats.team_config,
        "seat": "orc", "effort": "high",
    }
    seats.snapshot.assert_called_once_with("orc")
    assert argv[1] == seats.codex_bin
    assert "--no-daemon" in argv
    for flag, value in [("-C", str(tmp_path / "repo")), ("-p", snapshot), ("-m", "gpt-5.4"),
                        ("-s", "danger-full-access"), ("-a", "never")]:
        assert argv[argv.index(flag) + 1] == value
    if case == "resume":
        assert argv[argv.index("resume") + 1] == "thread-123"
    else:
        assert "resume" not in argv[2:-1]
    assert "private mail" not in text
