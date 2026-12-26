# codechi:test zut
import pytest

from dan.deck.collect.team_manifests import team_manifests
from dan.testing import scheduler as loop
from dan.testing.deck import fake_deck


@pytest.mark.parametrize("case,teams_dir,files,want", [
    pytest.param("standard", None, [],
                 ["codeteam/teams/codeteam.toml", "devlop/team-codeteam-jj/design/codeteam-jj/teams/codeteam-jj.toml",
                  "codeteam/teams/moot.toml"], id="standard"),
    pytest.param("fixture", "fixture", [], ["codeteam/teams/codeteam.toml", "codeteam/teams/moot.toml"],
                 id="fixture"),
    pytest.param("unknown-user", "~nosuchuser/teams", [], [], id="unknown-user-teams-dir"),
    pytest.param("placed", None, ["devlop/team-x/team/manifest/x.toml"],
                 ["devlop/team-x/team/manifest/x.toml"], id="placed-only"),
    pytest.param("placed-design", None,
                 ["devlop/team-x/team/manifest/x.toml", "devlop/team-x/design/d/teams/x.toml"],
                 ["devlop/team-x/team/manifest/x.toml"], id="placed-before-design"),
    pytest.param("placed-home", None, ["codeteam/teams/x.toml", "devlop/team-x/team/manifest/x.toml"],
                 ["devlop/team-x/team/manifest/x.toml"], id="placed-before-home"),
])
def test_team_manifests(case, teams_dir, files, want):
    for rel in ("codeteam/teams/moot.toml", "codeteam/teams/codeteam.toml",
                "devlop/team-codeteam-jj/design/codeteam-jj/teams/codeteam-jj.toml",
                "devlop/team-codeteam-jj/design/codeteam-jj/teams/moot.toml",
                "devlop/team-codeteam/design/codeteam-maint/teams/codeteam.toml",
                "devlop/team-moot/design/mootx01/README.md", "devlop/team-bench/team/notes.txt"):
        loop.files.ensure_folder((loop.root / rel).parent)
        loop.files.write_text(loop.root / rel, "")
    root = loop.root / case if files else loop.root
    for rel in files:
        loop.files.ensure_folder((root / rel).parent)
        loop.files.write_text(root / rel, "")
    if teams_dir == "fixture":
        teams_dir = root / "codeteam/teams"
    got = team_manifests(fake_deck(), teams_dir, home=root / "codeteam", devlop=root / "devlop")
    assert [str(p.relative_to(root)) for p in got] == want
