# codechi:test zit
"""Landing step outcomes, environment and zone matching contracts."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from dan.landing.landing import outcomes
from dan.landing.landing.workspace import team_env
from dan.landing.reach.paths import touches_zone
from landing_cases import memory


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
