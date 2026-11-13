"""Unit coverage for routing messages to another team's manifest."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import cli  # noqa: E402


@pytest.fixture
def teams(tmp_path):
    for name in ("tessera", "codeteam", "moot"):
        (tmp_path / f"{name}.toml").write_text(f'product = "{name}"\n')
    return {
        "tessera": SimpleNamespace(product="tessera", manifest=str(tmp_path / "tessera.toml")),
        "codeteam": SimpleNamespace(product="codeteam", manifest=str(tmp_path / "codeteam.toml")),
    }


def test_request_to_codeteam_routes_to_codeteam(teams, tmp_path):
    assert cli.other_team(teams["tessera"], "codeteam", "REQUEST") == tmp_path / "codeteam.toml"


def test_note_to_codeteam_orchestrator_routes_to_codeteam(teams, tmp_path):
    assert cli.other_team(teams["tessera"], "Orc-Codeteam", "NOTE") == tmp_path / "codeteam.toml"


def test_answer_to_codeteam_stays_local(teams):
    assert cli.other_team(teams["tessera"], "codeteam", "ANSWER") is None


def test_answer_to_moot_orchestrator_routes_to_moot(teams, tmp_path):
    assert cli.other_team(teams["tessera"], "Orc-Moot", "ANSWER") == tmp_path / "moot.toml"


def test_note_to_own_orchestrator_stays_local(teams):
    assert cli.other_team(teams["tessera"], "Orc-Tessera", "NOTE") is None


def test_note_to_missing_team_stays_local(teams):
    assert cli.other_team(teams["tessera"], "Orc-Nobody", "NOTE") is None


def test_codeteam_answer_to_tessera_orchestrator_routes_to_tessera(teams, tmp_path):
    assert cli.other_team(teams["codeteam"], "Orc-Tessera", "ANSWER") == tmp_path / "tessera.toml"
