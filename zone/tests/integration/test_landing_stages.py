# codechi:test zit
"""Landing step outcomes, environment and overlap contracts."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from dan.landing.comment_only.entries import landing_message, overlapping, recheck_row
from dan.landing.landing import outcomes
from dan.landing.landing.workspace import team_env
from dan.landing.reach.paths import docs_only, touches_zone
from dan.testing.landing_folders import memory


def test_stage_decisions(subtests):
    ports = memory()
    team = SimpleNamespace(cfg={}, root=Path("/tree"), m={"env": {"TMPDIR": "/tree"}}, manifest=Path("/tree/team.toml"))
    configured = SimpleNamespace(**(vars(team) | {"m": {**team.m, "land": {"hang_min": 7, "hang_cpu_pct": 3}}}))

    def case(label, fn, expected):
        with subtests.test(label):
            assert fn() == expected

    def outcome(rc, text, records):
        with patch.object(outcomes, "records_pass", return_value=records):
            return outcomes.step_outcome(ports, rc, text)

    case(
        "unit environment hang defaults",
        lambda: {k: team_env(ports, team, "unit").get(k) for k in ("CODETEAM_HANG_WINDOW", "CODETEAM_HANG_CPU_PCT")},
        {"CODETEAM_HANG_WINDOW": "600", "CODETEAM_HANG_CPU_PCT": "1"},
    )
    case(
        "integration environment hang overrides",
        lambda: {
            k: team_env(ports, configured, "integration").get(k)
            for k in ("CODETEAM_HANG_WINDOW", "CODETEAM_HANG_CPU_PCT")
        },
        {"CODETEAM_HANG_WINDOW": "420", "CODETEAM_HANG_CPU_PCT": "3"},
    )
    case(
        "integration environment group keys",
        lambda: {k: team_env(ports, team, "integration").get(k) for k in ("GROUP", "CODETEAM_TEST_GROUP")},
        {"GROUP": "integration", "CODETEAM_TEST_GROUP": "integration"},
    )

    case("step success", lambda: outcome(0, "ok", False), "PASS")
    case("step failure", lambda: outcome(1, "bad", False), "FAIL")
    case("step nonzero passing records", lambda: outcome(1, "records", True), "PASS")
    case("hung overrides success", lambda: outcome(0, "before\n  zone-test: HUNG  \nafter", True), "HUNG")
    case("hung overrides failure", lambda: outcome(1, "zone-test: HUNG", False), "HUNG")
    case("hung marker must be a whole line", lambda: outcome(0, "prefix zone-test: HUNG suffix", False), "PASS")

    zones = {"a": ["src/a", "shared"], "b": ["src/b"], "all": ["."]}
    case("touches nested zone folder", lambda: touches_zone(zones, ["src/a/f.py"], "a"), True)
    case("touches exact zone folder", lambda: touches_zone(zones, ["shared"], "a"), True)
    case("touches rejects prefix sibling", lambda: touches_zone(zones, ["src/ab/f.py"], "a"), False)
    case("touches dot covers everything", lambda: touches_zone(zones, ["outside/f.py"], "all"), True)
    case("touches unknown zone", lambda: touches_zone(zones, ["src/a/f.py"], "missing"), False)
    case("docs only nonempty", lambda: docs_only(["a.md", "guide.txt"], [".md", ".txt"]), True)
    case("docs only mixed files", lambda: docs_only(["a.md", "src/a.py"], [".md", ".txt"]), False)
    case("docs only empty files", lambda: docs_only([], [".md"]), False)
    case(
        "landing message",
        lambda: landing_message("wo-2", "a", "one\ntwo"),
        "wo-2 (a)\n\none\ntwo\n\nWork-Order: wo-2\nZone: a\nLanded-By: ccdan land-one\n",
    )

    landings = [
        ("first", ["src/a/readme.md"]),
        ("second", ["src/b/x.py"]),
        ("third", ["src/a/x.py"]),
        ("second", ["src/b/y.py"]),
        ("fourth", ["src/a/z.py"]),
    ]
    case(
        "overlap ignores docs preserves order and deduplicates",
        lambda: overlapping(zones, landings, ["a", "b"], [".md"]),
        ["second", "third", "fourth"],
    )
    case("overlap ignores untested zone", lambda: overlapping(zones, [("b-only", ["src/b/x.py"])], ["a"], [".md"]), [])
    case(
        "overlap dot covers all non-doc files",
        lambda: overlapping(zones, [("doc", ["else/a.md"]), ("code", ["else/a.py"])], ["all"], [".md"]),
        ["code"],
    )
    case(
        "recheck row",
        lambda: recheck_row("merge123", "wo-2", ("wo-1", "wo-0"), ["z", "a"], "now"),
        {"time": "now", "M": "merge123", "wo": "wo-2", "overlapping": ["wo-1", "wo-0"], "zones": ["a", "z"]},
    )
