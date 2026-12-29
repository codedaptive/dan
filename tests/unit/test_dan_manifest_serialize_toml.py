import tomllib

import pytest

from dan.manifest.serialize_toml import serialize_toml


@pytest.mark.parametrize("table", [
    pytest.param(
        {
            "harness": {"claude": True, "codex": True},
            "codex": {
                "path": "/opt/bin/codex",
                "version": "1.2.3",
                "hooks_sha256": {"team-one": "abc123", "team.two": "def456"},
            },
        },
        id="nested-install",
    ),
    pytest.param(
        {
            "projects": {
                "/work/team one": {"trust_level": "trusted"},
                "/work/café": {"trust_level": "untrusted"},
            },
            "features": {"multi_agent": True},
        },
        id="project-paths",
    ),
    pytest.param(
        {
            "project": {
                "name": 'A "quoted" project',
                "description": "first line\nsecond line",
                "paths": ["/work/one", "/work/two"],
                "settings": {"enabled": False, "threads": 4},
            },
        },
        id="project-values",
    ),
])
def test_serialize_toml(table):
    result = serialize_toml(table)
    assert isinstance(result, bytes)
    assert tomllib.loads(result.decode("utf-8")) == table
