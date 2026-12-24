# codechi:test rit
"""Unit coverage for routing messages to another team's manifest."""
from dan.testing.commands import commands
from dan.testing import scheduler as loop
from dan.cli.other_team import other_team
from types import SimpleNamespace

import pytest



@pytest.fixture
def teams(tmp_path):
    for name in ("tessera", "codeteam", "codeteam-jj", "moot"):
        loop.files.write(tmp_path / f"{name}.toml", f'product = "{name}"\n')
    loop.files.write(tmp_path / "ccjin.toml", 'product = "jin"\n')
    loop.files.write(tmp_path / "aaa.toml", b"\xff\xfe")
    loop.files.write(tmp_path / "moot.toml", 'product = "moot"\n[seats]\norchestrator = "Boss"\n')
    loop.files.write(tmp_path / "tessera.toml", 'product = "tessera"\n[seats]\norchestrator = "Chief"\n')
    return {
        "tessera": SimpleNamespace(product="tessera", manifest=str(tmp_path / "tessera.toml"),
                                   t=SimpleNamespace(m={"seats": {"orchestrator": "Chief"}})),
        "codeteam": SimpleNamespace(product="codeteam", manifest=str(tmp_path / "codeteam.toml"),
                                    t=SimpleNamespace(m={})),
        "codeteam-jj": SimpleNamespace(product="codeteam-jj", manifest=str(tmp_path / "codeteam-jj.toml"),
                                       t=SimpleNamespace(m={})),
    }


@pytest.mark.parametrize("source, recipient, kind, expected", [
    pytest.param("tessera", "codeteam", "REQUEST", "codeteam.toml", id="request-codeteam"),
    pytest.param("tessera", "ccdan", "REQUEST", "codeteam.toml", id="request-ccdan"),
    pytest.param("tessera", "CCDan", "REQUEST", "codeteam.toml", id="request-ccdan-case"),
    pytest.param("tessera", "ccdan", "ANSWER", None, id="answer-ccdan"),
    pytest.param("tessera", "CCDan", "NOTE", None, id="note-ccdan"),
    pytest.param("tessera", "Orc-Codeteam", "NOTE", "codeteam.toml", id="note-codeteam-orc"),
    pytest.param("tessera", "codeteam", "ANSWER", None, id="answer-codeteam"),
    pytest.param("tessera", "Orc-Moot", "ANSWER", "moot.toml", id="answer-moot-orc"),
    pytest.param("tessera", "Moot-Orc", "NOTE", "moot.toml", id="note-moot-suffix-orc"),
    pytest.param("tessera", "Tessera-Orc", "NOTE", None, id="own-suffix-orc"),
    pytest.param("tessera", "Nobody-Orc", "NOTE", None, id="missing-suffix-team"),
    pytest.param("tessera", "Orc-Tessera", "NOTE", None, id="own-orc"),
    pytest.param("tessera", "Orc-Nobody", "NOTE", None, id="missing-team"),
    pytest.param("codeteam", "Orc-Tessera", "ANSWER", "tessera.toml", id="answer-tessera-orc"),
    pytest.param("codeteam-jj", "Orc-Jin", "ANSWER", "ccjin.toml", id="answer-jin-orc"),
    pytest.param("codeteam-jj", "Orc-Codeteam-jj", "ANSWER", None, id="own-codeteam-jj-orc"),
    pytest.param("tessera", "Orc-Ting", "NOTE", "teams/ting-team.toml", id="checkout-peer"),
    pytest.param("tessera", "Boss", "NOTE", "moot.toml", id="peer-seat"),
    pytest.param("tessera", "boss", "NOTE", "moot.toml", id="peer-seat-case-insensitive"),
    pytest.param("tessera", "Orchestrator", "NOTE", None, id="peer-default-is-not-address"),
    pytest.param("tessera", "Orchestrator", "NOTE", "explicit-default.toml", id="peer-explicit-default-seat"),
    pytest.param("tessera", "Chief", "NOTE", None, id="own-seat"),
])
def test_other_team(teams, tmp_path, no_live_teams, source, recipient, kind, expected):
    loop.files.ensure_folder(no_live_teams)
    loop.files.write(no_live_teams / "ting-team.toml", 'product = "ting"\n')
    if expected == "explicit-default.toml":
        loop.files.write(tmp_path / "explicit-default.toml",
            'product = "explicit-default"\n[seats]\norchestrator = "Orchestrator"\n'
        )
    actual = other_team(commands(), teams[source], recipient, kind)
    if expected is None:
        assert actual is None
    else:
        assert actual == tmp_path / expected
