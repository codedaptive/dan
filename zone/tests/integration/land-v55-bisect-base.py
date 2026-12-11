"""Load-only probe failures do not determine bisect blame."""
import importlib
import json
import sys

import pytest

bisect = importlib.import_module("land-v55-bisect")
validation, published, fails, cl = bisect.validation, bisect.published, bisect.fails, bisect.cl
P, C1, C2, C3, TIER = bisect.P, bisect.C1, bisect.C2, bisect.C3, bisect.TIER


@pytest.mark.parametrize("base_row, alone, runs, reruns, zone, suffix, breaking", [
    ({"time": "earlier", "commit": P, "result": "pass", "seconds": 0,
      "tests": [], "skipped": True, "last_pass": "o" * 40},
     {C3: "fail", P: "pass", C2: "fail"}, [C3, P, C1, C2, C2],
     [(C3, "run web"), (P, "run web"), (C2, "run web"), (C2, "run web")], "web",
     "; bisect pppppppppp..3333333333 names 2222222222, squash change-two from zone/web", C2),
    ({"time": "earlier", "commit": P, "result": "pass", "seconds": 1,
      "tests": [{"name": "web", "result": "pass", "seconds": 1}]},
     {C3: "fail", C2: "pass"}, [C3, C1, C2],
     [(C3, "run web"), (C2, "run web")], "app",
     "; bisect pppppppppp..3333333333 names 3333333333, squash change-three from zone/app", C3),
], ids=["load-at-base", "load-at-step"])
def test_validate_one_sorts_bisect_probe_failures(validation, monkeypatch, base_row, alone, runs, reruns, zone, suffix, breaking):
    published(validation, [(P, "change-p", "app"), (C1, "change-one", "app"),
                           (C2, "change-two", "web"), (C3, "change-three", "app")])
    (validation.team.dir / "validation-results.jsonl").write_text(json.dumps(base_row) + "\n")
    validation.results.update({C3: [("fail", "web")], P: [("fail", "web")],
                               C1: [("pass", "")], C2: [("fail", "web"), ("fail", "web")]})
    orig, actual_reruns = cl.check_at, []

    def check_at(team, tier, commit, stage, disk=None, log=None, suite=None):
        if suite is None:
            return orig(team, TIER, commit, stage, disk, log)
        actual_reruns.append((commit, suite))
        return {"hash": commit, "result": alone[commit], "tail": "", "seconds": 1, "time": "t"}

    monkeypatch.setattr(cl, "check_at", check_at)
    cl.validate_one(validation.team, dict(TIER, rerun="run {test}"), C3)

    assert validation.commits == runs
    items = cl.load_findings(validation.team, "validation")
    assert len(items) == 1
    assert (items[0]["id"], items[0]["test"], items[0]["zone"], items[0]["what"], items[0]["bisect"]) == (
        "validation#1", "web", zone, fails("web", C3) + suffix,
        {"from": P, "to": C3, "breaking": breaking, "reason": None})
    assert actual_reruns == reruns


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
