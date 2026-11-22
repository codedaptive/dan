"""Puts the repo's share/ on sys.path once, so the pytest files here import share modules by name.

It also holds the fixtures the pytest files here share; none of them is autouse.

The hyphenated scripts here run as `python3 FILE`, never load this file, and set up their own imports.
"""
import contextlib
import json
import posixpath
import sys
from pathlib import Path, PurePosixPath
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

SHARE = str(Path(__file__).resolve().parents[2] / "share")
if SHARE not in sys.path:
    sys.path.insert(0, SHARE)


@pytest.fixture
def fake_land():
    """Returns a function that builds a fake land module whose land_entry is a Mock with the given side effect."""
    def build(land_entry=None):
        return SimpleNamespace(Lock=lambda team_: contextlib.nullcontext(), entry_members=lambda e: e["tips"],
                               land_entry=Mock(side_effect=land_entry), CONFLICT=2)
    return build


@pytest.fixture
def queued_entry(tmp_path):
    """Returns a function that writes an entry as JSON to tmp_path/name and returns that path."""
    def write(name, entry):
        path = tmp_path / name
        path.write_text(json.dumps(entry))
        return path
    return write


@pytest.fixture
def fake_queue():
    """Returns FakeQueue: a build queue over a job list that records each update and rejects the given tickets."""
    return FakeQueue


class FakeQueue:
    def __init__(self, jobs, rejected=()):
        self.jobs = jobs
        self.rejected = rejected
        self.calls = []

    def all(self):
        return self.jobs

    def update(self, ticket, change, expect=None):
        self.calls.append((ticket, change, expect))
        return None if ticket in self.rejected else {"ticket": ticket, **change}


class VirtualPath(PurePosixPath):
    """A path whose resolve is lexical and whose only directory is /virtual/request-42/.jj, so the module's path checks
    (resolve, is_dir) touch no file system."""

    def resolve(self):
        return VirtualPath(posixpath.normpath(self))

    def is_dir(self):
        return self == VirtualPath("/virtual/request-42/.jj")


@pytest.fixture
def virtual_paths(monkeypatch):
    """Returns nothing; fakes the widen module's Path with VirtualPath, one directory /virtual/request-42/.jj."""
    import codeteam_jj_widen_request
    monkeypatch.setattr(codeteam_jj_widen_request, "Path", VirtualPath)


@pytest.fixture
def finished():
    """Returns a function that builds a finished-process result (returncode 0, empty stdout and stderr by default)."""
    def build(returncode=0, stdout="", stderr=""):
        return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)
    return build
