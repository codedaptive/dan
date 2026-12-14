"""Wuji workflow and command fixtures shared by the zone tests."""
from pathlib import Path

import pytest


@pytest.fixture
def wire(tmp_path, monkeypatch):
    monkeypatch.setenv("CODETEAM_JJ_TEST_MARKER", "preserved")
    from dan.program.wujiflow import workflow
    from dan.testing.wujiflow import HistoryCommands

    return HistoryCommands(workflow, tmp_path, str(Path.home() / ".local/bin/ccwuji"), Path.home())


@pytest.fixture
def flow(tmp_path):
    from dan.testing.wujiflow import fake_workflow
    from dan.wujiflow.api import Workflow

    return fake_workflow(Workflow, tmp_path)


@pytest.fixture
def ccwuji_case(tmp_path, monkeypatch, wire):
    from dan.testing.wujiflow import command_case

    manifest = tmp_path / "team.toml"
    wire.files.write_text(manifest, '[land]\nhistory = "ccwuji"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    wire.files.ensure_folder(tmp_path / ".git")
    return command_case(tmp_path)


@pytest.fixture
def history(flow, tmp_path):
    from dan.testing.wujiflow import configured_history

    return configured_history(flow, tmp_path)
