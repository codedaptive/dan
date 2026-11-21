


def test_relink_creates_session_folder_but_skips_other_missing_folders(runtime_codeteam, monkeypatch, tmp_path):
    class FakeTeam:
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
