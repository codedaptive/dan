"""The setup the land tests in this folder share: load_entry, the one way they load bin/codeteam-land (or another
file) as a fresh module; team, the Mock team of the landing-set tests; tm_folders, the folders fixture of the
Time Machine folder tests; and FakeTeam and enqueue, the queue team and queue entries of the queue tests.

A test file gets it with `setup = importlib.import_module("land-v55-setup")`: this folder is first on sys.path both
when the file runs as `python3 FILE` and under pytest's prepend import mode. The runners also run this file as a
script, so importing it only defines names. It holds no state, since sys.modules keeps one copy for every file of a
run.

This file holds the one copy of load_entry and team. zone/tests/integration/land-v55-setup.py loads it by path and
binds both, so the scripts here that the integration tests run (land-v54.py, land-v55-refused-publish.py,
land-v55-send-back.py, land-v55-zit-passes.py), which then import that folder's module under this name, get the same
functions.
"""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path
from types import MappingProxyType, SimpleNamespace
from unittest.mock import Mock, patch

import pytest

LAND = Path(__file__).resolve().parents[2] / "bin" / "codeteam-land"
# What subprocess.run returns by default while a module executes, so loading it runs no real command.
QUIET = MappingProxyType({"stdout": "", "returncode": 0})


def load_entry(name, path=LAND, *, run=QUIET, env=None, clear=False, register=False):
    """A new module named name, executed from path (default bin/codeteam-land); each call executes it again, so a test
    may set names on it. While it executes, subprocess.run returns SimpleNamespace(**run), raises run when it is an
    exception, or is the real one when run is None; env patches os.environ (emptied first when clear); register puts
    the module in sys.modules under name before it executes."""
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    if register:
        sys.modules[name] = module
    with ExitStack() as stack:
        if env is not None:
            stack.enter_context(patch.dict(os.environ, env, clear=clear))
        if isinstance(run, BaseException):
            stack.enter_context(patch.object(subprocess, "run", side_effect=run))
        elif run is not None:
            stack.enter_context(patch.object(subprocess, "run", return_value=SimpleNamespace(**run)))
        loader.exec_module(module)
    return module


def team(cfg=None, env=None):
    """A Mock team with zones A and B, cfg answering c(), env as its manifest env, and fresh queue, reviews and wo
    folders in a new temporary folder."""
    obj = Mock()
    obj.cfg = cfg or {}
    obj.m = {"env": env or {}}
    obj.c.side_effect = lambda key, default: obj.cfg.get(key, default)
    obj.zones = {"A": ["a", "shared"], "B": ["b", "shared"]}
    obj.root = Path("/team")
    obj.repo = Path("/repo")
    obj.integration = "integration"
    obj.landing = "landing"
    obj.lab = False
    obj.manifest = Path("/team.toml")
    obj.dir = Path(tempfile.mkdtemp(prefix="land-set-unit-"))
    for name in ("queue", "reviews", "wo"):
        (obj.dir / name).mkdir()
    return obj


def tm_folders(cl):
    """The folders fixture on cl: a one-zone v5.5 team, its Time Machine fake time_machine and cfg, with folder creation faked."""
    @pytest.fixture
    def folders(tmp_path, monkeypatch):
        repo = tmp_path / "repo"
        (repo / ".git").mkdir(parents=True)
        record = tmp_path / "record.json"
        record.touch()
        team = SimpleNamespace(repo=repo, root=tmp_path, dir=tmp_path / "land", m={"base": "main"},
                               integration="integration", zones={"app": ["app"]}, save_wo=Mock(),
                               wo_file=lambda name: record,
                               c=lambda key, default: False if key == "seed_index" else default)
        time_machine = SimpleNamespace(build_dirs=Mock(side_effect=lambda path: [path / "DerivedData"]), exclude=Mock())
        monkeypatch.setattr(cl, "codeteam_tm", time_machine)
        monkeypatch.setattr(cl, "git", Mock(return_value=SimpleNamespace(returncode=0)))
        monkeypatch.setattr(cl, "jj_config", Mock(return_value=tmp_path / "config"))
        monkeypatch.setattr(cl, "ensure_ccwuji_repo", Mock())
        monkeypatch.setattr(cl, "zone_folder_paths", Mock(return_value=["app"]))
        monkeypatch.setattr(cl, "root_links", Mock())
        monkeypatch.setattr(cl, "now", Mock(return_value="now"))
        monkeypatch.setattr(cl, "out", Mock(return_value="base"))
        monkeypatch.setattr(cl, "link_team_skills", Mock(return_value=([], [])))
        monkeypatch.setattr(cl.codeteam_jj, "add_zone_folder",
                            Mock(side_effect=lambda repo, path, *args, **kwargs: path.mkdir()))
        monkeypatch.setattr(cl.codeteam_jj, "add_request_folder",
                            Mock(side_effect=lambda repo, zone, path, *args, **kwargs: path.mkdir()))
        return SimpleNamespace(team=team, time_machine=time_machine, cfg=tmp_path / "config")
    return folders


class FakeTeam:
    """A queue team at path, with cl.Team's wo_file, wo and save_wo and fresh wo, queue, reviews and findings folders."""

    def __init__(self, cl, path):
        self.dir = path
        self.repo = path
        for name in ("wo_file", "wo", "save_wo"):
            setattr(self, name, getattr(cl.Team, name).__get__(self))
        for folder in ("wo", "queue", "reviews", "findings"):
            (path / folder).mkdir()


def enqueue(team, rows):
    """Queue one entry per (wo, review, hold, reviewer, requested) row, with a pending Stage 3 record when reviewer."""
    for number, (wo, review, hold, reviewer, requested) in enumerate(rows, 1):
        team.save_wo({"wo": wo, "zone": "Z", "tree": "/x", "base": "b"})
        entry = {"wo": wo, "wos": [wo], "tip": "abc", "base": "b", "zones": ["Z"],
                 "review": review, "queued": "2026"}
        if hold is not None:
            entry["hold"] = hold
        (team.dir / "queue" / f"{number:02}-{wo}.json").write_text(json.dumps(entry))
        if reviewer:
            record = {"stage": 3, "wo": wo, "requested": requested,
                      "reviewers": {reviewer: "pending"}, "state": "pending"}
            (team.dir / "reviews" / f"{wo}.json").write_text(json.dumps(record))
