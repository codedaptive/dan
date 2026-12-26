# codechi:test zut
import json

import pytest

from dan.landing.publication.publish_refusals import publish_refusals
from dan.landing.review.findings import save_findings
from dan.model.process import Result
from dan.paths.landing import PUBLISHED_FILE


MAIN = "a" * 40
CANDIDATE = "b" * 40
IN_RANGE = "c" * 40
OUTSIDE = "d" * 40


@pytest.mark.parametrize(
    "findings, expected, unread_wos",
    [
        pytest.param(
            [{"id": "security#1", "state": "open", "kind": "security", "severity": 3,
              "commit": IN_RANGE, "where": "lib/x.py:12", "zone": "land"}],
            [("security#1", "sev 3", "lib/x.py:12", "land")], False, id="security-sev3-by-commit",
        ),
        pytest.param(
            [{"id": "cctao#1", "state": "open", "kind": "security", "severity": 2,
              "by": "cctao", "wos": ["work-one"]}],
            [("cctao#1",)], False, id="security-by-wo",
        ),
        pytest.param(
            [{"id": "security#2", "state": "open", "kind": "security", "severity": 2,
              "change_id": "change-one", "where": "lib/x.py:12", "zone": "land"}],
            [("security#2", "sev 2", "lib/x.py:12", "land")], False, id="security-by-change-id",
        ),
        pytest.param(
            [{"id": "security#3", "state": "open", "kind": "security", "severity": 2,
              "feature": "change-one", "where": "lib/x.py:12", "zone": "land"}],
            [("security#3", "sev 2", "lib/x.py:12", "land")], False, id="security-by-feature",
        ),
        pytest.param(
            [{"id": "spec#1", "state": "open", "kind": "spec", "severity": 1,
              "change_id": "change-one", "where": "lib/x.py:12", "zone": "land"}],
            [("spec#1", "severity-1", "lib/x.py:12", "land")], False, id="sev1-other-kind-by-change-id",
        ),
        pytest.param(
            [{"id": "validation#1", "state": "open", "kind": "test", "severity": 2,
              "by": "validation", "commits": [IN_RANGE], "test": "tests/test_example.py::test_it"}],
            [("validation#1",)], False, id="validation",
        ),
        pytest.param(
            [{"id": "closed-security#1", "state": "closed", "kind": "security", "severity": 3,
              "commit": IN_RANGE},
             {"id": "closed-spec#1", "state": "closed", "kind": "spec", "severity": 1,
              "change_id": "change-one"},
             {"id": "closed-validation#1", "state": "closed", "kind": "test", "severity": 2,
              "by": "validation", "commits": [IN_RANGE], "test": "tests/test_example.py::test_it"},
             {"id": "outside#1", "state": "open", "kind": "security", "severity": 1,
              "commit": OUTSIDE, "change_id": "change-outside", "wos": ["work-outside"]},
             {"id": "outside-spec#1", "state": "open", "kind": "spec", "severity": 1,
              "commit": OUTSIDE},
             {"id": "outside-validation#1", "state": "open", "kind": "test", "severity": 2,
              "by": "validation", "commits": [OUTSIDE]},
             {"id": "closed-feature#1", "state": "closed", "kind": "security", "severity": 2,
              "feature": "change-one", "change_id": "change-one"},
             {"id": "outside-feature#1", "state": "open", "kind": "security", "severity": 2,
              "feature": "change-outside"},
             {"id": "other#1", "state": "open", "kind": "spec", "severity": 2,
              "commit": IN_RANGE}],
            [], False, id="clean",
        ),
        pytest.param(
            [{"id": "string-severity#1", "state": "open", "kind": "spec", "severity": "1",
              "commit": IN_RANGE}],
            [("string-severity#1",)], False, id="sev1-string",
        ),
        pytest.param(
            [{"id": "security#1", "state": "open", "kind": "security", "severity": 1,
              "commit": IN_RANGE},
             {"id": "spec#1", "state": "open", "kind": "spec", "severity": 1,
              "change_id": "change-one"}],
            [("security#1",), ("spec#1",)], False, id="multiple-findings",
        ),
        pytest.param([], [("change-one", "backfill-wos")], True, id="unread-wos"),
    ],
)
def test_publish_refusals(landing_case, findings, expected, unread_wos):
    ports, team = landing_case
    rows = [
        {"time": "now", "commit": IN_RANGE, "change_id": "change-one", "zone": "land",
         "landed": IN_RANGE, "wos": ["work-one"]},
        {"time": "now", "commit": OUTSIDE, "change_id": "change-outside", "zone": "land",
         "landed": OUTSIDE, "wos": ["work-outside"]},
    ]
    if unread_wos:
        del rows[0]["wos"]
    ports.files.write_text(team.dir / PUBLISHED_FILE, "".join(json.dumps(row) + "\n" for row in rows))
    ports.files.ensure_folder(team.dir / "findings")
    save_findings(team, "review", findings, ports=ports)
    calls = []

    def git(call):
        calls.append((call.argv, str(call.cwd)))
        return 0, Result(0, f"{IN_RANGE}\n".encode())

    def history_git(args, folder):
        calls.append((("git", *args), str(folder)))
        return ports.git_history.log(str(folder), (args[-1],))

    ports.proc.programs["git"] = git
    ports.history_git = history_git
    result = publish_refusals(ports, team, MAIN, CANDIDATE)
    assert calls[0] == (("git", "rev-list", f"{MAIN}..{CANDIDATE}"), str(team.repo))
    assert all(argv[1] in ("rev-list", "log") for argv, _ in calls)
    if not unread_wos:
        assert len(calls) == 1
    assert len(result) == len(expected)
    assert all(all(token in reason for token in tokens) for tokens, reason in zip(expected, result))
