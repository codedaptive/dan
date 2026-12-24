# codechi:test zit
from types import SimpleNamespace

import pytest

from dan.paths.env_name import env_name
from dan.runtime.init.create import cmd_init


@pytest.mark.parametrize("case", ["fresh", "old-moved", "both-kept"])
def test_team_links_home(case, init_git_team, tmp_path, monkeypatch):
    home, git, make = init_git_team
    monkeypatch.setenv(env_name("CODETEAM_GH"), "/usr/bin/true")
    monkeypatch.setenv("HERDR_PLUGIN_CONFIG_DIR", str(home / ".config/herdr-test"))
    session, team = make(extra='links = ["other"]\nmode = "lab"\ntrust = false\n')
    manifest = team.manifest
    manifest.write_text(manifest.read_text().replace(str(tmp_path / "team"), str(home / "devlop/team-p"))
                        .replace('enabled = true', 'enabled = false'))
    team = session.Team(manifest)
    team.home.mkdir(parents=True)
    (team.home / "MISSION.md").write_text("A test team\n")
    settings = home / ".claude/settings.json"
    settings.parent.mkdir(parents=True)
    settings.write_text('{"permissions":{"allow":["moot_memory_search"]}}')
    generator = home / "dev_docs/simple-machines-docs/shared/agent_catalog/v4/generate.py"
    generator.parent.mkdir(parents=True)
    generator.write_text("pass\n")
    (team.repo / "runtime").mkdir()
    (team.repo / "runtime/tracked.txt").write_text("tracked\n")
    git("add", "runtime/tracked.txt")
    git("commit", "-q", "-m", "add runtime lane")
    git("remote", "add", "origin", str(tmp_path / "repo"))

    old = home / "devlop/team-links"
    new = home / ".local/state/codeteam/team-links"
    if case != "fresh":
        old.mkdir(parents=True)
        (old / "other--p.log").write_bytes(b"old\x00\xff\r\n")
    if case == "both-kept":
        (old / "a--b.log").write_bytes(b"unique\x00\xfe\n")
        new.mkdir(parents=True)
        (new / "other--p.log").write_bytes(b"new\x00\xfd\n")

    cmd_init(session, team, SimpleNamespace(all_lanes=False, lanes="runtime", dry_run=False,
                                           manifest=str(manifest)))

    assert team.link_channel("other") == home / ".local/state/codeteam/team-links/other--p.log"
    assert (new / "other--p.log").is_file()
    if case == "fresh":
        assert not old.exists()
        assert (new / "other--p.log").read_bytes() == b""
    elif case == "old-moved":
        assert (new / "other--p.log").read_bytes() == b"old\x00\xff\r\n"
        assert not old.exists()
    else:
        assert (new / "other--p.log").read_bytes() == b"new\x00\xfd\n"
        assert (old / "other--p.log").read_bytes() == b"old\x00\xff\r\n"
        assert (new / "a--b.log").read_bytes() == b"unique\x00\xfe\n"
        assert not (old / "a--b.log").exists()
