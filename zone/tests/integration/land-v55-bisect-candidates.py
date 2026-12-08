"""Bisect candidates begin after the last passing validation."""
import importlib
import json

import pytest

bisect = importlib.import_module("land-v55-bisect")
validation = bisect.validation
published = bisect.published
passing = bisect.passing
cl = bisect.cl
P, C1, C2, C3, TIER = bisect.P, bisect.C1, bisect.C2, bisect.C3, bisect.TIER


@pytest.mark.parametrize("pass_commit, pass_landed", [
    (P, "a" * 40),
    ("b" * 40, P),
], ids=["pass-is-published-commit", "pass-is-landed"])
def test_bisect_blame_stays_after_passing_row(validation, pass_commit, pass_landed):
    published(validation, [("0" * 40, "before", "app", "0" * 40),
                           (pass_commit, "passing", "app", pass_landed),
                           (C1, "first-after", "web", C1),
                           (C2, "second-after", "app", C2),
                           (C3, "last", "app", "4" * 40)])
    passing(validation)
    failed = {"time": "later", "commit": C3, "result": "fail", "seconds": 1,
              "tests": [{"name": "web", "result": "fail", "seconds": 1}]}
    with (validation.team.dir / "validation-results.jsonl").open("a") as log:
        log.write(json.dumps(failed) + "\n")
    validation.results.update({commit: [("fail", "web")] * 4
                               for commit in ("0" * 40, "a" * 40, P, C1, C2, "4" * 40)})

    answer = cl.bisect_blame(validation.team, TIER, failed)

    assert validation.commits
    assert set(validation.commits) <= {"1111111111111111111111111111111111111111",
                                       "2222222222222222222222222222222222222222",
                                       "4444444444444444444444444444444444444444"}
    assert answer["bisect"]["breaking"] == "1111111111111111111111111111111111111111"
