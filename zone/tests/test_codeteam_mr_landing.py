"""Landing backend refusals under history "mr" made before calling Mortar, plus the read-back refusals after publish
and back-out (zone/tests/integration/test_codeteam_mr_landing_real.py proves join, land, publish and reset_integration on real Mortar)."""

import json
from pathlib import Path

import pytest

import codeteam_jj as layer


@pytest.mark.parametrize("moved", [True, False], ids=["base-moved", "base-unmoved-after-publish"])
def test_publish(mr_case, moved):
    repo, config, calls, answers, run = mr_case
    answers[("rev-parse", "main")] = (0, "other\n" if moved else "old\n")
    answers[("rev-parse", "integration")] = (0, "new\n")
    args = ("publish", "--json", "--actor", "codeteam-land")
    answers[args] = (0, json.dumps({"verb": "publish", "ok": True, "outcome": "published", "lines": []}))
    with pytest.raises(layer.PublishRefused):
        layer.publish(repo, "main", "integration", "old", config=config, run=run)
    if moved:
        assert all(argv[0] != str(Path.home() / ".local/bin/mr") for argv, _ in calls)
    else:
        # mr answers ok, yet the base still reads the old commit afterwards: the read-back refuses.
        assert ([str(Path.home() / ".local/bin/mr"), *args], repo) in calls


def test_reset_integration(mr_case):
    repo, config, calls, answers, run = mr_case
    args = ("back-out", "--json", "--actor", "codeteam-land")
    answers[args] = (0, json.dumps({"verb": "back-out", "ok": True, "outcome": "backed-out",
                                    "lines": [], "integration": "base"}))
    answers[("rev-parse", "main")] = (0, "other\n")
    with pytest.raises(layer.JjError):
        layer.reset_integration(repo, "integration", "main", config=config, run=run)
    assert ([str(Path.home() / ".local/bin/mr"), *args], repo) in calls
    assert all("jj" not in Path(argv[0]).name for argv, _ in calls)
