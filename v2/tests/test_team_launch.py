# codechi:test rit
"""Launch export, resume and home isolation rules with in-memory sessions."""
import os
import pwd
import re
import shlex
import uuid

import pytest

from dan.model.team import Session
from dan.team.constants import CODETEAM2, CT_HOME
from dan.team.team import Team


@pytest.mark.parametrize("transcript_at_launch_cwd", [False, True], ids=["no-transcript", "transcript"])
def test_write_launch_script_resume_requires_transcript_at_launch_cwd(tmp_path, team_inputs, transcript_at_launch_cwd):
    cwd = tmp_path / "zwt" / "alpha"
    team = Team(*team_inputs(tmp_path, env={"HOME": str(tmp_path)},
                            manifest={"lanes": [{"name": "alpha", "path": ".", "workdir": str(cwd)}]}))
    files = team.ports.files
    other_cwd = tmp_path / "old-cwd"
    slug = re.sub("[^A-Za-z0-9]", "-", str(cwd if transcript_at_launch_cwd else other_cwd))
    transcript = tmp_path / ".claude/projects" / slug / "sid-old.jsonl"
    files.ensure_folder(transcript.parent)
    files.write_text(transcript, "{}\n")

    path, sid = team.write_launch_script(Session("alpha", "Coord-alpha", "lane", "alpha", other_cwd),
                                         resume_sid="sid-old")
    assert files.info(path).mode == 0o755
    lines = files.read_text(path).splitlines()
    assert shlex.split(next(line for line in lines if line.startswith("cd ")).split(" || ")[0]) == ["cd", str(cwd)]
    words = shlex.split(next(line for line in lines if line.startswith("exec ")))
    if transcript_at_launch_cwd:
        assert words[words.index("--resume") + 1] == "sid-old"
        assert sid == "sid-old"
    else:
        assert "--resume" not in words
        assert words[words.index("--session-id") + 1] == sid
        assert str(uuid.UUID(sid)) == sid
        assert sid != "sid-old"


@pytest.mark.parametrize("mail", [None, "[codeteam] #1 NOTE from orc to alpha: hi"], ids=["no-mail", "mail"])
def test_write_launch_script_fresh_prompt_reads_handoff(tmp_path, team_inputs, mail):
    team = Team(*team_inputs(tmp_path, env={"HOME": str(tmp_path)}, lanes=["alpha"]))
    path, _ = team.write_launch_script(team.session("alpha"), mail=mail)
    script = team.ports.files.read_text(path)
    words = shlex.split(script[script.index("\nexec ") + 1:])
    assert f"Read your handoff first: {CODETEAM2} handoff {team.manifest} --read." in words[-1]
    assert "If you wrote a handoff" not in words[-1]
    assert "reports/handoff.md" not in words[-1]


@pytest.mark.parametrize("check", ["env-expanded", "no-real-home"])
def test_write_launch_script_uses_isolated_home(tmp_path, team_inputs, check):
    home = tmp_path
    team = Team(*team_inputs(home, env={"HOME": str(home)}, lanes=["alpha"], manifest={"env": {"EXAMPLE_PATH": "~/e"}}))
    path, _ = team.write_launch_script(team.session("alpha"))
    script = team.ports.files.read_text(path).replace(str(CT_HOME), "")
    if check == "env-expanded":
        assert f"export EXAMPLE_PATH={home / 'e'}" in script
    else:
        script = script.replace(str(tmp_path), "")
        no_real_home = pwd.getpwuid(os.getuid()).pw_dir not in script
        no_process_home = os.path.expanduser("~") not in script
        assert no_real_home
        assert no_process_home


def launch_exports(team_inputs, d, key, land=False, env=None):
    team = Team(*team_inputs(d, env={"HOME": str(d)}, product="smoke", lanes=["alpha"],
                             manifest={"env": env or {}, "land": {"enabled": land}}))
    path, _ = team.write_launch_script(team.session(key))
    out = {}
    for line in team.ports.files.read_text(path).splitlines():
        if line.startswith("export ") and "=" in line:
            name, value = line[len("export "):].split("=", 1)
            out[name] = shlex.split(value)[0] if value else ""
    return out


def test_landing_lane_keeps_session_incremental_setting(tmp_path, team_inputs):
    exports = launch_exports(team_inputs, tmp_path, "alpha", land=True, env={"CARGO_INCREMENTAL": "1"})
    assert exports.get("CARGO_INCREMENTAL") == "1"


def test_every_session_gets_zone_mk_and_only_a_lane_gets_its_walls(tmp_path, team_inputs):
    zone_mk = str(CT_HOME / "zone" / "zone.mk")
    orc = launch_exports(team_inputs, tmp_path, "orc")
    lane = launch_exports(team_inputs, tmp_path, "alpha")
    assert orc.get("MAKEFILES") == zone_mk
    assert "CODETEAM_SWT" not in orc
    assert "CODETEAM_ZONE" not in orc
    assert lane.get("MAKEFILES") == zone_mk
    assert "CODETEAM_SWT" in lane
    assert lane.get("CODETEAM_ZONE") == "pkg/alpha"


def test_a_lane_names_the_ledger_folder_the_patrol_reads(tmp_path, team_inputs):
    orc = launch_exports(team_inputs, tmp_path, "orc")
    standing = launch_exports(team_inputs, tmp_path, "alpha")
    lands = launch_exports(team_inputs, tmp_path, "alpha", land=True)
    assert "CODETEAM_LEDGER_ROOT" not in orc
    assert standing.get("CODETEAM_LEDGER_ROOT") == standing.get("CODETEAM_SWT")
    assert lands.get("CODETEAM_LEDGER_ROOT") == str(tmp_path / "workcrews/alpha")
    assert lands["CODETEAM_LEDGER_ROOT"] != lands["CODETEAM_SWT"]
