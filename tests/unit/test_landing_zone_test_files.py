# codechi:test zut
import pytest
from dan.landing.checks.selection import zone_test_files
from landing_cases import case  # noqa: F401


@pytest.mark.parametrize(
    "manifest,zones,zone,globs,files,expected",
    [
        (
            {"lanes": [{"name": "app", "path": "app"}, {"name": "sub", "path": "app/sub"}]},
            {"app": ["app"], "sub": ["app/sub"]},
            "app",
            [],
            ["app/tests/test_z.py", "app/sub/tests/test_nested.py", "app/test_a.py", "other/test_x.py"],
            ["app/test_a.py", "app/tests/test_z.py"],
        ),
        (
            {
                "lanes": [
                    {"name": "app", "path": ".", "owns": ["src/app", "tests/app"]}
                ]
            },
            {"app": ["src/app", "tests/app"]},
            "app",
            [],
            ["tests/other/test_x.py", "tests/app/test_z.py", "src/app/test_a.py"],
            ["src/app/test_a.py", "tests/app/test_z.py"],
        ),
        (
            {"lanes": [{"name": "app", "path": "app"}], "orchestrator_owns": ["tests/integration", "tools/*"]},
            {"app": ["app"]},
            "orc",
            [],
            ["app/tests/test_x.py", "tests/integration/test_z.py", "tools/test_a.py", "other/test_x.py"],
            ["tests/integration/test_z.py", "tools/test_a.py"],
        ),
        (
            {"lanes": [{"name": "app", "path": "app"}]},
            {"app": ["app"]},
            "app",
            ["app/specs/*.case"],
            ["app/specs/example.case", "app/src/main.py", "other/specs/example.case"],
            ["app/specs/example.case"],
        ),
        (
            {"lanes": [{"name": "app", "path": "app"}]},
            {"app": ["app"]},
            "app",
            [],
            ["app/main.py", "app/src/core.py", "other/test_x.py"],
            [],
        ),
    ],
    ids=["folder-nested", "owns", "orc", "test-glob", "source-only"],
)
def test_zone_test_files(case, manifest, zones, zone, globs, files, expected):
    ports, team = case
    team.m.update(manifest)
    team.m["land"]["test_globs"] = globs
    team.zones = zones
    assert zone_test_files(ports, team, zone, files) == expected
