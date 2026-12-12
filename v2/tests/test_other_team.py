"""Unit coverage for routing messages to another team's manifest."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import cli  # noqa: E402
from test_say import no_live_teams  # noqa: E402,F401


@pytest.fixture
def teams(tmp_path):
    for name in ("tessera", "codeteam", "codeteam-jj", "moot"):
        (tmp_path / f"{name}.toml").write_text(f'product = "{name}"\n')
    (tmp_path / "ccjin.toml").write_text('product = "jin"\n')
    (tmp_path / "aaa.toml").write_bytes(b"\xff\xfe")
    (tmp_path / "moot.toml").write_text('product = "moot"\n[seats]\norchestrator = "Boss"\n')
    (tmp_path / "tessera.toml").write_text('product = "tessera"\n[seats]\norchestrator = "Chief"\n')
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
    no_live_teams.mkdir()
    (no_live_teams / "ting-team.toml").write_text('product = "ting"\n')
    if expected == "explicit-default.toml":
        (tmp_path / "explicit-default.toml").write_text(
            'product = "explicit-default"\n[seats]\norchestrator = "Orchestrator"\n'
        )
    actual = cli.other_team(teams[source], recipient, kind)
    if expected is None:
        assert actual is None
    else:
        assert actual == tmp_path / expected
