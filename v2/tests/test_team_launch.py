# codechi:test rit
"""Launch export, resume and home isolation rules with in-memory sessions."""
import os
import re
import shlex
import tempfile
import uuid
from pathlib import Path

import pytest

from dan.model.env_prefix import env_prefix
from dan.model.team import Session
from dan.team.constants import CT_HOME
from dan.team.team import Team
from dan.testing.team import SAVE_PUSH_OFF


@pytest.mark.parametrize("transcript_at_launch_cwd", [False, True], ids=["no-transcript", "transcript"])
def test_write_launch_script_resume_requires_transcript_at_launch_cwd(tmp_path, team_inputs, transcript_at_launch_cwd):
    cwd = tmp_path / "zwt" / "alpha"
    team = Team(*team_inputs(tmp_path, manifest={"lanes": [{"name": "alpha", "path": ".", "workdir": str(cwd)}]}), SAVE_PUSH_OFF)
    files = team.ports.files
    other_cwd = tmp_path / "old-cwd"
    handoff = tmp_path / "workcrews/alpha/ledger/reports/handoff.md"
    files.ensure_folder(handoff.parent)
    files.write_text(handoff, "handoff")
    slug = re.sub("[^A-Za-z0-9]", "-", str(cwd if transcript_at_launch_cwd else other_cwd))
    transcript = tmp_path / ".claude/projects" / slug / "sid-old.jsonl"
    files.ensure_folder(transcript.parent)
    files.write_text(transcript, "{}\n")

    path, sid = team.write_launch_script(Session("alpha", "Coord-alpha", "lane", "alpha", other_cwd),
                                         resume_sid="sid-old")
    assert files.info(path).mode == 0o755
    lines = files.read_text(path).splitlines()
    cd_line = next(line for line in lines if line.startswith("cd "))
    changes_to_launch_cwd = shlex.split(cd_line.split(" || ")[0]) == ["cd", str(cwd)]
    assert changes_to_launch_cwd
    words = shlex.split(next(line for line in lines if line.startswith("exec ")))
    if transcript_at_launch_cwd:
        resumes_old = words[words.index("--resume") + 1] == "sid-old"
        assert resumes_old
        assert sid == "sid-old"
    else:
        omits_resume = "--resume" not in words
        assert omits_resume
        names_sid = words[words.index("--session-id") + 1] == sid
        assert names_sid
        assert str(uuid.UUID(sid)) == sid
        assert sid != "sid-old"
        prompt_names_handoff = str(handoff) in words[-1]
        assert prompt_names_handoff


@pytest.mark.parametrize("check", ["env-expanded", "no-real-home"])
def test_write_launch_script_uses_isolated_home(tmp_path, team_inputs, check, request):
    home = tmp_path
    if check == "no-real-home":
        temporary_home = tempfile.TemporaryDirectory(dir="/tmp")
        request.addfinalizer(temporary_home.cleanup)
        home = Path(temporary_home.name).resolve()
    team = Team(*team_inputs(home, lanes=["alpha"], manifest={"env": {"EXAMPLE_PATH": "~/e"}}), SAVE_PUSH_OFF)
    path, _ = team.write_launch_script(team.session("alpha"))
    script = team.ports.files.read_text(path).replace(str(CT_HOME), "")
    if check == "env-expanded":
        expanded = f"export EXAMPLE_PATH={home / 'e'}" in script
        assert expanded
    else:
        omits_real_home = os.path.expanduser("~") not in script
        assert omits_real_home


def launch_exports(team_inputs, d, key, land=False, env=None):
    team = Team(*team_inputs(d, product="smoke", lanes=["alpha"],
                             manifest={"env": env or {}, "land": {"enabled": land}}), SAVE_PUSH_OFF)
    path, _ = team.write_launch_script(team.session(key))
    out = {}
    for line in team.ports.files.read_text(path).splitlines():
        if line.startswith("export ") and "=" in line:
            name, value = line[len("export "):].split("=", 1)
            out[name] = shlex.split(value)[0] if value else ""
    return out


def test_landing_lane_keeps_session_incremental_setting(tmp_path, team_inputs):
    exports = launch_exports(team_inputs, tmp_path, "alpha", land=True, env={"CARGO_INCREMENTAL": "1"})
    keeps_incremental = exports.get("CARGO_INCREMENTAL") == "1"
    assert keeps_incremental


def test_every_session_gets_zone_mk_and_only_a_lane_gets_its_walls(tmp_path, team_inputs):
    zone_mk = str(CT_HOME / "zone" / "zone.mk")
    orc = launch_exports(team_inputs, tmp_path, "orc")
    lane = launch_exports(team_inputs, tmp_path, "alpha")
    orc_uses_zone_mk = orc.get("MAKEFILES") == zone_mk
    assert orc_uses_zone_mk
    orc_omits_swt = "CODETEAM_SWT" not in orc
    assert orc_omits_swt
    orc_omits_legacy_swt = env_prefix() + "SWT" not in orc
    assert orc_omits_legacy_swt
    orc_omits_zone = "CODETEAM_ZONE" not in orc
    assert orc_omits_zone
    orc_omits_legacy_zone = env_prefix() + "ZONE" not in orc
    assert orc_omits_legacy_zone
    lane_uses_zone_mk = lane.get("MAKEFILES") == zone_mk
    assert lane_uses_zone_mk
    lane_swt = "CODETEAM_SWT" in lane
    assert lane_swt
    names_lane_zone = lane.get("CODETEAM_ZONE") == "pkg/alpha"
    assert names_lane_zone


def test_a_lane_names_the_ledger_folder_the_patrol_reads(tmp_path, team_inputs):
    orc = launch_exports(team_inputs, tmp_path, "orc")
    standing = launch_exports(team_inputs, tmp_path, "alpha")
    lands = launch_exports(team_inputs, tmp_path, "alpha", land=True)
    orc_omits_ledger = "CODETEAM_LEDGER_ROOT" not in orc
    assert orc_omits_ledger
    orc_omits_legacy_ledger = env_prefix() + "LEDGER_ROOT" not in orc
    assert orc_omits_legacy_ledger
    ledger_matches_swt = standing.get("CODETEAM_LEDGER_ROOT") == standing.get("CODETEAM_SWT")
    assert ledger_matches_swt
    ledger_matches_workcrew = lands.get("CODETEAM_LEDGER_ROOT") == str(tmp_path / "workcrews/alpha")
    assert ledger_matches_workcrew
    distinct = lands["CODETEAM_LEDGER_ROOT"] != lands["CODETEAM_SWT"]
    assert distinct
