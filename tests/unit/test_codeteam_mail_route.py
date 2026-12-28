# codechi:test zit
"""Routing and outbox records for remote teams."""
import json
import pytest

from dan.team.mail_route import MailRoute


@pytest.fixture
def home(tmp_path, shared_files):
    shared_files.ensure_folder(tmp_path / "devlop")
    shared_files.write(tmp_path / "devlop" / ".codeteam-hosts.json", json.dumps({
        "machines": {"mac": {"local_name": "bob-mbpm", "ssh": "bob@bob-mbpm.local"},
                     "omega": {"local_name": "omega", "ssh": "claude@omega"}},
        "teams": {"moot": "omega"}}))
    return tmp_path


@pytest.fixture
def route(home, shared_files):
    return MailRoute(shared_files, shared_files.clock, str(home), str(home), "bob-mbpm.local", 47, {}, print,
                     str(home / "devlop/team-dan/design/dan/teams"))


def test_team_on_the_other_machine_goes_there(route, home):
    assert route.destination(str(home / "devlop/team-moot/team/manifest/moot.toml")) == "omega"


def test_team_not_listed_lives_on_the_mac_and_stays_here(route, home):
    assert route.destination(str(home / "devlop/team-jin/team/manifest/jin.toml")) is None


def test_on_omega_a_team_listed_there_stays_and_an_unlisted_one_goes_to_the_mac(route, home):
    route.node = "omega"
    assert route.destination(str(home / "devlop/team-moot/team/manifest/moot.toml")) is None
    assert route.destination(str(home / "devlop/team-dan/design/dan/teams/dan.toml")) == "mac"


def test_forwarded_mail_is_always_delivered_where_it_runs(route, home):
    route.env["CODETEAM_MAIL_FORWARDED"] = "1"
    assert route.destination(str(home / "devlop/team-moot/team/manifest/moot.toml")) is None


def test_no_hosts_file_changes_nothing(route, home):
    route.files.remove(home / "devlop" / ".codeteam-hosts.json")
    assert route.destination(str(home / "devlop/team-moot/team/manifest/moot.toml")) is None


def test_queued_entry_keeps_the_command_with_home_paths_relative(route, home, capsys):
    m = str(home / "devlop/team-moot/team/manifest/moot.toml")
    args = ["say", m, "general", "creator", "NOTE", "Orc-Moot", "hello there"]
    assert route.route_away(m, str(home / "devlop/team-dan/design/dan/v2/bin/codeteam2"), args)
    assert "queued for omega" in capsys.readouterr().out
    [f] = route.files.glob(home / "devlop/.codeteam-mail-outbox", "*.json")
    e = json.loads(route.files.read_text(f))
    assert e["to"] == "omega"
    assert e["program"] == "devlop/team-dan/design/dan/v2/bin/codeteam2"
    assert e["args"][1] == {"home": "devlop/team-moot/team/manifest/moot.toml"}
    assert e["args"][6] == "hello there"


def test_message_text_naming_a_path_is_not_rewritten(route, home):
    m = str(home / "devlop/team-moot/team/manifest/moot.toml")
    text = str(home / "devlop/team-moot/README.md")
    route.queue("omega", str(home / "devlop/x/codeteam2"), ["say", m, "general", "creator", "NOTE", "Orc-Moot", text])
    [f] = route.files.glob(home / "devlop/.codeteam-mail-outbox", "*.json")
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
    link = home / "devlop/team-dan/design/dan/teams/moot.toml"
    route.files.ensure_folder(link.parent)
    route.files.symlink(link, real)
    assert route.destination(str(link)) == "omega"


@pytest.mark.parametrize(
    ("path", "content", "expected"),
    [
        ("devlop/team-dan2x/team/manifest/dan-2x.toml",
         'worktree_root = "~/devlop/team-dan2x"', "mac"),
        ("devlop/team-dan/design/dan/teams/codeteam-jj.toml",
         'worktree_root = "~/devlop/team-codeteam-jj"', "mac"),
        ("/tmp/elsewhere/team-dan2x/team/manifest/dan-2x.toml",
         'worktree_root = "/tmp/elsewhere/team-dan2x"', None),
        ("devlop/team-dan2x/team/manifest/dan-2x.toml",
         'worktree_root = ', None),
    ],
    ids=["dan-2x", "install", "outside-home", "unparseable"],
)
def test_destination_for_team_folder_manifests(route, home, path, content, expected):
    route.node = "omega"
    manifest = home / path
    route.files.ensure_folder(manifest.parent)
    route.files.write(manifest, content)
    assert route.destination(str(manifest)) == expected
