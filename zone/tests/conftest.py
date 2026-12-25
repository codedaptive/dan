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


@pytest.fixture
def session():
    from types import SimpleNamespace

    from dan.hooks.session import Session
    from dan.paths.env_name import env_name

    def make(home):
        files = SimpleNamespace(expand_home=lambda path, home: str(path), realpath=lambda path: str(path))
        env = {"HOME": "/home/u"}
        if home is not None:
            env[env_name("CODETEAM_HOME")] = home
        return Session(SimpleNamespace(files=files), env, root=None, cwd=None, python=None,
                       parent_pid=None, stdin=None, stdout=None, stderr=None)
    return make
