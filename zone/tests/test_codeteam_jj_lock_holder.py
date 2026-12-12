"""Holder records for the real jj file locks."""

from contextlib import nullcontext
import json
import os
import sys
import time

import pytest


def _assert_record(text, before, after):
    assert text.endswith("\n")
    record, end = json.JSONDecoder().raw_decode(text)
    assert end == len(text) - 1
    assert set(record) == {"pid", "command", "since"}
    assert record["pid"] == os.getpid()
    assert record["command"] == "codeteam-land join 'wo x'"
    assert type(record["since"]) is int
    assert before <= record["since"] <= after


@pytest.mark.parametrize("old_text", [
    pytest.param("", id="empty"),
    pytest.param("x" * 500, id="older-longer"),
])
def test_exclusive(load_share, tmp_path, monkeypatch, old_text):
    jj = load_share("codeteam_jj.py")
    monkeypatch.setattr(sys, "argv", ["codeteam-land", "join", "wo x"])
    path = tmp_path / "lock"
    path.write_text(old_text)
    before = int(time.time())
    with jj._exclusive(path):
        text = path.read_text()
    after = int(time.time())
    assert path.exists()
    assert path.read_text() == ""
    _assert_record(text, before, after)


@pytest.mark.parametrize("held", [
    pytest.param(False, id="free"),
    pytest.param(True, id="held"),
])
def test_try_exclusive(load_share, tmp_path, monkeypatch, held):
    jj = load_share("codeteam_jj.py")
    monkeypatch.setattr(sys, "argv", ["codeteam-land", "join", "wo x"])
    path = tmp_path / "lock"
    before = int(time.time())
    with jj._exclusive(path) if held else nullcontext():
        holder = path.read_bytes() if held else None
        with jj._try_exclusive(path) as taken:
            assert taken is (not held)
            if held:
                assert path.read_bytes() == holder
            else:
                text = path.read_text()
        if held:
            assert path.read_bytes() == holder
            text = holder.decode()
        else:
            assert path.exists()
            assert path.read_text() == ""
    after = int(time.time())
    assert path.exists()
    assert path.read_text() == ""
    _assert_record(text, before, after)
