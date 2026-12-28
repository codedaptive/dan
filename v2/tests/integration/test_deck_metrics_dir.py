# codechi:test zit
import json
import pwd
from types import SimpleNamespace

import pytest

from dan.deck.collect import snapshot as collect
from dan.testing.deck import NOW
from deck_support import home, home_fixture, seated, seen
from loop_support import deck_inputs


@pytest.mark.parametrize("target,env,arg,decoy,expected", [
    (".local/state/ccdan/statusline", None, None, None, 3.2),
    ("elsewhere", "elsewhere", None, ".local/state/ccdan/statusline", 3.2),
    ("a", "~/b", "~/a", "b", 3.2),
    ("users/tessa/m", "~tessa/m", None, None, 3.2),
    (".local/state/ccdan/statusline", "~nosuchuser/m", None, None, None),
], ids=["default", "env", "argument-beats-env", "user-env", "unknown-user"])
def test_collect_metrics_dir(home, monkeypatch, target, env, arg, decoy, expected):
    kwargs = home_fixture(home)
    source = kwargs.pop("metrics_dir") / "repo-tessa.jsonl"
    log = home / target / "repo-tessa.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    if source != log:
        source.rename(log)
    if decoy:
        record = json.loads(log.read_text())
        record["raw"]["cost"]["total_cost_usd"] = 9.9
        losing_log = home / decoy / "repo-tessa.jsonl"
        losing_log.parent.mkdir(parents=True, exist_ok=True)
        losing_log.write_text(json.dumps(record) + "\n")
    if env:
        monkeypatch.setenv("CLAUDE_METRICS_DIR", env if env.startswith("~") else str(home / env))
    if arg:
        kwargs["metrics_dir"] = arg
    if env == "~nosuchuser/m":
        monkeypatch.chdir(home)
        relative_log = home / "~nosuchuser" / "m" / "repo-tessa.jsonl"
        relative_log.parent.mkdir(parents=True, exist_ok=True)
        relative_log.write_text(source.read_text())
    if env in ("~tessa/m", "~nosuchuser/m"):
        def getpwnam(name):
            if name != "tessa":
                raise KeyError(name)
            return SimpleNamespace(pw_dir=str(home / "users" / "tessa"))

        monkeypatch.setattr(pwd, "getpwnam", getpwnam)
    snap = collect.collect(seated(deck_inputs())[0], now=NOW, ps_text="", **kwargs)
    assert seen(snap)["metrics_dir"] == expected
