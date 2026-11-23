import pytest


def test_relink_creates_session_folder_but_skips_other_missing_folders(runtime_codeteam, monkeypatch, tmp_path):
    class FakeTeam:
        m = {}
        root = tmp_path / "root"
        assistants = ("Nagatha", "OwnHome", "External")

        def tiers(self):
            return ("integration",)

        def tier_wt(self, tier):
            return tmp_path / "checkouts" / tier

        def tier_dir(self, tier):
            return tmp_path / tier

        def managed(self, name):
            return name != "External"

        def tier_of(self, name):
            return "integration" if name != "OwnHome" else None

        def assistant_home(self, name):
            return tmp_path / "homes" / name

        def assistant_cwd(self, name):
            return tmp_path / "integration" / name

        def ledger(self, name):
            return tmp_path / "ledgers" / name

    calls = []

    def provision(team, folder, memory, *, quiet):
        calls.append((folder, memory, quiet))
        return True

    monkeypatch.setattr(runtime_codeteam, "provision_claude", provision)
    monkeypatch.setattr(runtime_codeteam, "foreign_claude", lambda path: False)
    monkeypatch.setattr(runtime_codeteam, "lane_cwd", lambda team, name, lane: tmp_path / "lanes" / name)
    monkeypatch.setattr(runtime_codeteam, "say_line", lambda line: None)
    (tmp_path / "integration" / "External").mkdir(parents=True)

    runtime_codeteam.relink_claude(FakeTeam(), {"lanes": {"cli": {}}})

    assert (tmp_path / "integration" / "Nagatha").is_dir()
    assert calls == [(tmp_path / "integration" / "Nagatha", tmp_path / "integration" / "agent-memory", True)]
    assert not (tmp_path / "homes" / "OwnHome").exists()
    assert not (tmp_path / "lanes" / "cli").exists()
    assert not (tmp_path / "checkouts" / "integration").exists()


@pytest.mark.parametrize(
    ("v55", "zone_exists", "foreign", "expected"),
    [
        pytest.param(True, True, False, "linked", id="v55-existing-zone"),
        pytest.param(True, False, False, "absent", id="v55-missing-zone"),
        pytest.param(True, True, True, "foreign", id="v55-foreign-claude"),
        pytest.param(False, True, False, "unlinked", id="non-v55-existing-zone"),
    ],
)
def test_relink_lane_zone_folder(runtime_codeteam, monkeypatch, tmp_path, v55, zone_exists, foreign, expected):
    class FakeTeam:
        m = {"land": {"v55": True}} if v55 else {}
        root = tmp_path / "root"
        repo = tmp_path / "repo"
        home = tmp_path / "home"
        assistants = ()

        def tiers(self):
            return ()

        def ledger(self, name):
            return tmp_path / "ledgers" / name

    t = FakeTeam()
    t.repo.mkdir()
    for entry in ("agents", "skills", "hooks", "rules", "commands"):
        (t.home / "claude" / entry).mkdir(parents=True)
    (t.home / "claude" / "settings.json").write_text("{}\n")
    zone = t.root / "zwt" / "training"
    if zone_exists:
        zone.mkdir(parents=True)
    if foreign:
        (zone / ".claude").mkdir()
        (zone / ".claude" / ".gitignore").write_text("local\n")
    monkeypatch.setattr(runtime_codeteam, "lane_cwd", lambda team, name, lane: tmp_path / "missing-lane")
    monkeypatch.setattr(runtime_codeteam, "say_line", lambda line: None)

    runtime_codeteam.relink_claude(t, {"lanes": {"training": {}}})

    if expected == "linked":
        assert (zone / ".claude" / "agents").resolve() == t.home / "claude" / "agents"
        assert (zone / ".claude" / "agent-memory").resolve() == t.ledger("training") / "memory"
    elif expected == "absent":
        assert not zone.exists()
    elif expected == "foreign":
        assert (zone / ".claude" / ".gitignore").read_text() == "local\n"
        assert not (zone / ".claude" / "agents").exists()
    else:
        assert not (zone / ".claude").exists()
