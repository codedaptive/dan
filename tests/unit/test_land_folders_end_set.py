# codechi:test zit
"""Manual set cleanup can race the last member's publication."""
import json
from types import SimpleNamespace

import pytest

from dan.landing.folders.set_command import cmd_set
from dan.landing.folders.sets import end_set
from dan.landing.land_files import SETS_FILE


@pytest.mark.parametrize("concurrent", [False, True])
def test_end_reports_each_release_and_is_repeatable(landing_case, concurrent, capsys):
    ports, team = landing_case
    team.m["land"] = {"enabled": True}
    path = team.dir / SETS_FILE
    members = [{"zone": "app", "wo": "w0"}, {"zone": "web", "wo": "w1"}]
    remaining = {"other": {"members": []}}
    team.save_record(path, {"pair": {"members": members}, **remaining})
    requests = [dict(wo=f"w{i}", zone="web" if i == 1 else "app", workspace=f"rwt-w{i}",
                     tree=f"/gone/{i}", held=i == 6) for i in range(7)]
    for rec in requests:
        partner = "app" if rec["zone"] == "web" else "web"
        team.save_wo(dict(rec, partners=[partner], v55_set="pair", merge_parents=["base", partner]))

    def report(line):
        print(line)
        if concurrent and line == "set pair: w6 taken out of the set":
            team.save_record(path, remaining)

    ports.emit = report
    args = SimpleNamespace(end=True, name="pair", members=[])
    cmd_set(ports, team, args)
    assert [team.wo(rec["wo"]) for rec in requests] == requests
    assert json.loads(ports.files.read_text(path)) == remaining
    assert capsys.readouterr().out.splitlines() == [
        *(f"set pair: w{i} taken out of the set" for i in range(7)),
        "set pair: already ended" if concurrent else "set pair: ended",
    ]
    saved = ports.files.info(path)
    cmd_set(ports, team, args)
    assert ports.files.info(path) == saved
    assert capsys.readouterr().out == "set pair: already ended\n"


def test_end_without_set_file_does_not_create_one(landing_case, capsys):
    ports, team = landing_case
    team.m["land"] = {"enabled": True}
    args = SimpleNamespace(end=True, name="pair", members=[])
    cmd_set(ports, team, args)
    assert capsys.readouterr().out == "set pair: already ended\n"
    assert not ports.files.exists(team.dir / SETS_FILE)
    args.members = ["app:w"]
    with pytest.raises(SystemExit) as error:
        cmd_set(ports, team, args)
    assert error.value.code == 2


def test_end_keeps_replacement_with_same_name(landing_case, capsys):
    ports, team = landing_case
    path = team.dir / SETS_FILE
    old = {"named": "first", "members": [{"zone": "app", "wo": "W"}]}
    new = {"pair": dict(old, named="later")}
    team.save_record(path, new)
    end_set(ports, team, "pair", old)
    assert json.loads(ports.files.read_text(path)) == new
    assert "kept the new set" in capsys.readouterr().out
