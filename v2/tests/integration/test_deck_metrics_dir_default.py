# codechi:test zit
import pytest

from dan.deck.collect import snapshot as collect
from dan.testing.deck import NOW, ReadOnlyHerdr
from deck_support import REL, home, home_fixture, iso, seen, write_jsonl  # noqa: F401
from loop_support import deck_inputs


@pytest.mark.parametrize(("folder", "arg", "env", "cost"), [
    (REL["metrics_dir"], None, None, 5.4),
    ("other-metrics", None, "~/other-metrics", 8.7),
    ("arg-metrics", "~/arg-metrics", None, 6.1),
], ids=["default", "environment", "argument"])
def test_collect_metrics_dir_default(home, monkeypatch, folder, arg, env, cost):  # noqa: F811
    kwargs = home_fixture(home)
    del kwargs["metrics_dir"]
    metrics = home / folder
    metrics.mkdir(parents=True, exist_ok=True)
    write_jsonl(metrics / "repo-tessa.jsonl", [{
        "ts": iso(NOW - 60), "session_id": "sid-orc", "cwd": str(home / "repo-tessa"),
        "raw": {"session_id": "sid-orc", "cost": {"total_cost_usd": cost}},
    }])
    if env:
        monkeypatch.setenv("CLAUDE_METRICS_DIR", env)
    if arg:
        kwargs["metrics_dir"] = arg
    snap = collect.collect(deck_inputs(), now=NOW, herdr=ReadOnlyHerdr([], []), ps_text="", **kwargs)
    assert seen(snap)["metrics_dir"] == cost
