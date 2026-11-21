"""Check checked-in manifests with the CLI's team loader and its lab tier rule.

The import fixture restores environment changes, avoids the herdr socket lookup,
clears import-time numeric settings, and prevents bytecode writes beside the CLI.
HOME is redirected as insurance against filesystem side effects during construction.
"""

import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
MANIFESTS = sorted((ROOT / "teams").glob("*.toml"))


def test_manifests_exist():
    assert MANIFESTS, "No team manifests found"


@pytest.mark.parametrize("path", MANIFESTS, ids=lambda path: path.name)
def test_manifest_loads(path, runtime_codeteam, monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    try:
        runtime_codeteam.Team(path)
    except SystemExit as exc:
        pytest.fail(f"{path.name}: the codeteam loader rejects it: {exc.code}")


def test_lab_assistant_rejects_integration_tier(runtime_codeteam, monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    path = tmp_path / "lab.toml"
    path.write_text(
        'product = "scratch"\n'
        f'repo = {json.dumps(str(tmp_path / "repo"))}\n'
        'base = "main"\n'
        'mode = "lab"\n'
        '[[assistants]]\n'
        'name = "test-assistant"\n'
        'tier = "integration"\n'
    )

    with pytest.raises(SystemExit) as exc:
        runtime_codeteam.Team(path)
    assert "tier must be one of design" in str(exc.value.code)
    assert "test-assistant" in str(exc.value.code)
