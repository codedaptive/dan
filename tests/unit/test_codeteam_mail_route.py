"""Mail to a team on the other machine (Bob 12-07): share/codeteam_mail_route.py."""
import importlib.util
import json
import os
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[2]


def load(name, path):
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_loader(name, SourceFileLoader(name, str(path)))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CODETEAM_MAIL_FORWARDED", raising=False)
    (tmp_path / "devlop").mkdir()
    (tmp_path / "devlop" / ".codeteam-hosts.json").write_text(json.dumps({
        "machines": {"mac": {"local_name": "bob-mbpm", "ssh": "bob@bob-mbpm.local"},
                     "omega": {"local_name": "omega", "ssh": "claude@omega"}},
        "teams": {"moot": "omega"}}))
    return tmp_path


@pytest.fixture
def route(home, monkeypatch):
    mod = load("codeteam_mail_route", TOOL / "share" / "codeteam_mail_route.py")
    monkeypatch.setattr(mod.platform, "node", lambda: "bob-mbpm.local")
    return mod


def test_team_on_the_other_machine_goes_there(route, home):
    assert route.destination(str(home / "devlop/team-moot/team/manifest/moot.toml")) == "omega"


def test_team_not_listed_lives_on_the_mac_and_stays_here(route, home):
    assert route.destination(str(home / "devlop/team-jin/team/manifest/jin.toml")) is None


def test_on_omega_a_team_listed_there_stays_and_an_unlisted_one_goes_to_the_mac(route, home, monkeypatch):
    monkeypatch.setattr(route.platform, "node", lambda: "omega")
    assert route.destination(str(home / "devlop/team-moot/team/manifest/moot.toml")) is None
    assert route.destination(str(home / "devlop/team-codeteam-jj/design/codeteam-jj/teams/codeteam-jj.toml")) == "mac"


def test_forwarded_mail_is_always_delivered_where_it_runs(route, home, monkeypatch):
    monkeypatch.setenv("CODETEAM_MAIL_FORWARDED", "1")
    assert route.destination(str(home / "devlop/team-moot/team/manifest/moot.toml")) is None


def test_no_hosts_file_changes_nothing(route, home):
    (home / "devlop" / ".codeteam-hosts.json").unlink()
    assert route.destination(str(home / "devlop/team-moot/team/manifest/moot.toml")) is None


def test_queued_entry_keeps_the_command_with_home_paths_relative(route, home, capsys):
    m = str(home / "devlop/team-moot/team/manifest/moot.toml")
    args = ["say", m, "general", "creator", "NOTE", "Orc-Moot", "hello there"]
    assert route.route_away(m, str(home / "devlop/team-codeteam-jj/design/codeteam-jj/v2/bin/codeteam2"), args)
    assert "queued for omega" in capsys.readouterr().out
    [f] = list((home / "devlop/.codeteam-mail-outbox").glob("*.json"))
    e = json.loads(f.read_text())
    assert e["to"] == "omega"
    assert e["program"] == "devlop/team-codeteam-jj/design/codeteam-jj/v2/bin/codeteam2"
    assert e["args"][1] == {"home": "devlop/team-moot/team/manifest/moot.toml"}
    assert e["args"][6] == "hello there"


def test_message_text_naming_a_path_is_not_rewritten(route, home):
    m = str(home / "devlop/team-moot/team/manifest/moot.toml")
    text = str(home / "devlop/team-moot/README.md")
    route.queue("omega", str(home / "devlop/x/codeteam2"), ["say", m, "general", "creator", "NOTE", "Orc-Moot", text])
    [f] = list((home / "devlop/.codeteam-mail-outbox").glob("*.json"))
    assert json.loads(f.read_text())["args"][6] == text


def test_a_path_under_the_bob_link_counts_as_home(route, home):
    assert route.home_relative("/Users/bob/devlop/x.toml") == "devlop/x.toml"


def test_a_scratch_manifest_only_named_like_a_team_stays_here(route, home, tmp_path_factory):
    """creator hotfix 12-08: tests' scratch moot.toml files sent fake mail to omega."""
    scratch = tmp_path_factory.mktemp("scratch") / "moot.toml"
    scratch.write_text("")
    assert route.destination(str(scratch)) is None
    assert route.destination(str(home / "devlop/elsewhere/moot.toml")) is None
    assert route.destination("moot.toml") is None


def test_a_link_to_the_team_manifest_still_goes_there(route, home):
    real = home / "devlop/team-moot/team/manifest/moot.toml"
    real.parent.mkdir(parents=True)
    real.write_text("")
    link = home / "devlop/team-codeteam-jj/design/codeteam-jj/teams/moot.toml"
    link.parent.mkdir(parents=True)
    link.symlink_to(real)
    assert route.destination(str(link)) == "omega"
