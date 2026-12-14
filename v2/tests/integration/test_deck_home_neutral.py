"""The deck on another Mac: HOME is a tmp folder and every path the deck is given (a collect argument, an
environment variable, a team_manifests argument, the log's variable, the manifest's repo and worktree_root) uses ~.
The team's paths in the snapshot and the log land under that home, and the snapshot names no /Users/bob path
outside that home."""
from conftest import deck_inputs
import json

import pytest

from conftest import integration_only
from dan.testing.deck import NOW, ReadOnlyHerdr
from deck_support import REL, SEEN, home, home_fixture, seen  # noqa: F401 (home is a pytest fixture)
from dan.deck.collect import snapshot as collect
from dan.deck.server.log_error import log_error
from dan.deck.collect.team_manifests import team_manifests

ENV = {"queue_dir": "CODETEAM_QUEUE_DIR", "queue_conf": "CODETEAM_QUEUE_CONF"}


@integration_only
@pytest.mark.parametrize(("key", "env"), [
    ("teams_dir", None), ("projects_dir", None), ("tasks_dir", None), ("state_dir", None),
    ("metrics_dir", None), ("metrics_dir", "CLAUDE_METRICS_DIR"),
    ("queue_dir", None), ("queue_dir", "CODETEAM_QUEUE_DIR"),
    ("queue_conf", None), ("queue_conf", "CODETEAM_QUEUE_CONF"),
])
def test_collect_reads_tilde_paths_under_home(home, monkeypatch, key, env):  # noqa: F811
    """One folder given as ~/<rel> (as the argument, or by its variable with the argument left out); every folder
    is still read."""
    kwargs = home_fixture(home)
    del kwargs[key]
    if env:
        monkeypatch.setenv(env, f"~/{REL[key]}")
    else:
        kwargs[key] = f"~/{REL[key]}"
    snap = collect.collect(deck_inputs(), now=NOW, herdr=ReadOnlyHerdr([], []), ps_text="", **kwargs)
    assert seen(snap) == SEEN


@integration_only
@pytest.mark.parametrize(("teams_dir", "args", "want"), [
    ("~/fixture", {}, ["fixture/x.toml"]),
    (None, {"home": "~/ct", "devlop": "~/dv"}, ["ct/teams/x.toml", "dv/team-y/team/manifest/y.toml"]),
], ids=["teams_dir", "home-and-devlop"])
def test_team_manifests_expands_tilde(home, teams_dir, args, want):  # noqa: F811
    for rel in ("fixture/x.toml", "ct/teams/x.toml", "dv/team-y/team/manifest/y.toml"):
        (home / rel).parent.mkdir(parents=True, exist_ok=True)
        (home / rel).write_text("")
    assert team_manifests(deck_inputs(), teams_dir, **args) == [home / rel for rel in want]


@integration_only
def test_log_expands_tilde(home, monkeypatch):  # noqa: F811
    monkeypatch.setenv("CODETEAM_DECK_LOG", "~/logs/deck.log")
    log_error(deck_inputs(), "boom")
    assert (home / "logs" / "deck.log").read_text().endswith(" boom\n")


@integration_only
def test_deck_on_another_home(home, monkeypatch):  # noqa: F811
    """Every given path uses ~; the metrics folder and the log are left to their defaults under Path.home()."""
    home_fixture(home)
    for key, var in ENV.items():
        monkeypatch.setenv(var, f"~/{REL[key]}")
    kwargs = {key: f"~/{rel}" for key, rel in REL.items() if key not in ENV and key != "metrics_dir"}
    snap = collect.collect(deck_inputs(), now=NOW, herdr=ReadOnlyHerdr([], []), ps_text="", cache=collect.Cache(), **kwargs)
    assert seen(snap) == SEEN
    team = snap["teams"][0]
    assert (team["home"], team["root"]) == (str(home / "team-tessa" / "team"), str(home / "team-tessa"))
    log_error(deck_inputs(), "collect failed")
    assert (home / "Library" / "Logs" / "codeteam-deck.log").read_text().endswith(" collect failed\n")
    # The tmp home may itself sit under /Users/bob, so paths under it are taken out before the check.
    assert "/Users/bob" not in json.dumps(snap).replace(str(home), "~")
