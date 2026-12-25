# codechi:test zit
"""Routing and outbox records for remote teams."""
import json
import pytest

from dan.paths.mail_hosts import mail_hosts
from dan.paths.mail_outbox import mail_outbox
from dan.team.mail_route import MailRoute


@pytest.fixture
def home(tmp_path, shared_files):
    shared_files.ensure_folder(mail_hosts(tmp_path).parent)
    shared_files.write(mail_hosts(tmp_path), json.dumps({
        "machines": {"mac": {"local_name": "bob-mbpm", "ssh": "bob@bob-mbpm.local"},
                     "omega": {"local_name": "omega", "ssh": "claude@omega"}},
        "teams": {"moot": "omega"}}))
    return tmp_path


@pytest.fixture
def route(home, shared_files):
    return MailRoute(shared_files, shared_files.clock, str(home), str(home), "bob-mbpm.local", 47, {}, print)


def test_team_on_the_other_machine_goes_there(route, home):
    assert route.destination(str(home / "devlop/team-moot/team/manifest/moot.toml")) == "omega"


def test_team_not_listed_lives_on_the_mac_and_stays_here(route, home):
    assert route.destination(str(home / "devlop/team-jin/team/manifest/jin.toml")) is None


def test_on_omega_a_team_listed_there_stays_and_an_unlisted_one_goes_to_the_mac(route, home):
    route.node = "omega"
    assert route.destination(str(home / "devlop/team-moot/team/manifest/moot.toml")) is None
    assert route.destination(str(home / "devlop/team-codeteam-jj/design/codeteam-jj/teams/codeteam-jj.toml")) == "mac"


def test_forwarded_mail_is_always_delivered_where_it_runs(route, home):
    route.env["CODETEAM_MAIL_FORWARDED"] = "1"
    assert route.destination(str(home / "devlop/team-moot/team/manifest/moot.toml")) is None


def test_no_hosts_file_changes_nothing(route, home):
    route.files.remove(mail_hosts(home))
    assert route.destination(str(home / "devlop/team-moot/team/manifest/moot.toml")) is None


def test_queued_entry_keeps_the_command_with_home_paths_relative(route, home, capsys):
    m = str(home / "devlop/team-moot/team/manifest/moot.toml")
    args = ["say", m, "general", "creator", "NOTE", "Orc-Moot", "hello there"]
    assert route.route_away(m, str(home / "devlop/team-codeteam-jj/design/codeteam-jj/v2/bin/codeteam2"), args)
    assert "queued for omega" in capsys.readouterr().out
    [f] = route.files.glob(mail_outbox(home), "*.json")
    e = json.loads(route.files.read_text(f))
    assert sorted(e) == ["args", "program", "queued", "to"]
    assert e["program"] == "devlop/team-codeteam-jj/design/codeteam-jj/v2/bin/codeteam2"
    assert e["to"] == "omega"
    assert e["args"][1] == {"home": "devlop/team-moot/team/manifest/moot.toml"}
    assert e["args"][6] == "hello there"


def test_message_text_naming_a_path_is_not_rewritten(route, home):
    m = str(home / "devlop/team-moot/team/manifest/moot.toml")
    text = str(home / "devlop/team-moot/README.md")
    route.queue("omega", str(home / "devlop/x/codeteam2"), ["say", m, "general", "creator", "NOTE", "Orc-Moot", text])
    [f] = route.files.glob(mail_outbox(home), "*.json")
    assert json.loads(route.files.read_text(f))["args"][6] == text


def test_a_path_under_the_bob_link_counts_as_home(route, home):
    assert route.home_relative("/Users/bob/devlop/x.toml") == "devlop/x.toml"


def test_a_scratch_manifest_only_named_like_a_team_stays_here(route, home):
    """creator hotfix 12-08: tests' scratch moot.toml files sent fake mail to omega."""
    scratch = home / "scratch" / "moot.toml"
    route.files.ensure_folder(scratch.parent)
    route.files.write(scratch, "")
    assert route.destination(str(scratch)) is None
    assert route.destination(str(home / "devlop/elsewhere/moot.toml")) is None
    assert route.destination("moot.toml") is None


def test_a_link_to_the_team_manifest_still_goes_there(route, home):
    real = home / "devlop/team-moot/team/manifest/moot.toml"
    route.files.ensure_folder(real.parent)
    route.files.write(real, "")
    link = home / "devlop/team-codeteam-jj/design/codeteam-jj/teams/moot.toml"
    route.files.ensure_folder(link.parent)
    route.files.symlink(link, real)
    assert route.destination(str(link)) == "omega"
