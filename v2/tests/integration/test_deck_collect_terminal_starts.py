# codechi:test rit
import json
from concurrent.futures import Future
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.deck.collect.snapshot import collect
from dan.testing.deck import NOW
from deck_support import silent_lane_fixture, write_manifest
from loop_support import deck_inputs


@pytest.mark.parametrize("products", [("tessa", "beta"), ("tessa", "beta", "gamma")], ids=["two", "three"])
def test_collect_hung_terminal_sessions_share_one_wait(tmp_path, monkeypatch, products):
    folders = silent_lane_fixture(tmp_path, tmp_path / "wt-a")
    for product in products[1:]:
        home = tmp_path / f"team-{product}" / "team"
        (home / "v2" / "launch").mkdir(parents=True)
        (home / "team.json").write_text(json.dumps({"product": product, "lanes": {}}))
        (home / "v2" / "state.json").write_text("{}")
        write_manifest(folders["teams_dir"] / f"{product}.toml", product, home.parent, tmp_path / f"repo-{product}")

    ports = deck_inputs()
    lists = {f"dan-{product}": Mock() for product in products}
    opened, submitted = [], []

    def open_terminals(session):
        opened.append(session)
        return SimpleNamespace(list=lists[session])

    class HungFuture(Future):
        def result(self, timeout=None):
            ports.clock.sleep(timeout)
            raise TimeoutError()

    class Pool:
        def __init__(self, max_workers):
            pass

        def submit(self, fn, *args, **kwargs):
            for session, list_terminals in lists.items():
                if fn is list_terminals:
                    submitted.append((session, ports.clock.monotonic()))
                    return HungFuture()
            future = Future()
            try:
                future.set_result(fn(*args, **kwargs))
            except Exception as error:
                future.set_exception(error)
            return future

        def shutdown(self, wait=True):
            pass

    monkeypatch.setattr("dan.deck.collect.snapshot.ThreadPoolExecutor", Pool)
    ports = replace(ports, open_terminals=open_terminals)
    before = ports.clock.monotonic()
    snap = collect(ports, now=NOW, ps_text="", **folders)
    elapsed = ports.clock.monotonic() - before

    sessions = sorted(f"dan-{product}" for product in products)
    assert sorted(opened) == sessions
    assert sorted(session for session, _ in submitted) == sessions
    assert sorted(error for error in snap["errors"] if error.startswith("terminals ")) == [
        f"terminals {session}: no answer in 15 s" for session in sessions
    ]
    assert elapsed == 15
    assert all(started == before for _, started in submitted)
