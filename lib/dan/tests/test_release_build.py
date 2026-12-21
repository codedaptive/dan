# codechi:test zut
import pytest

from dan.model.release_build import ReleaseBuild


@pytest.mark.parametrize("rows,expected", [
    pytest.param(
        [{"status": "completed", "conclusion": "success", "url": "https://example.test/1"}],
        ("passed", "https://example.test/1"),
        id="passed",
    ),
    pytest.param(
        [{"status": "completed", "conclusion": "failure", "url": "https://example.test/2"}],
        ("failed", "https://example.test/2"),
        id="failed",
    ),
    pytest.param(
        [{"status": "completed", "conclusion": "cancelled", "url": "https://example.test/3"}],
        ("failed", "https://example.test/3"),
        id="cancelled",
    ),
    pytest.param(
        [{"status": "in_progress", "conclusion": "", "url": "https://example.test/4"}],
        ("pending", "https://example.test/4"),
        id="running",
    ),
    pytest.param(
        [{"status": "queued", "conclusion": "", "url": "https://example.test/5"}],
        ("pending", "https://example.test/5"),
        id="queued",
    ),
    pytest.param(
        [
            {"status": "completed", "conclusion": "failure", "url": "https://example.test/6"},
            {"status": "completed", "conclusion": "success", "url": "https://example.test/7"},
        ],
        ("failed", "https://example.test/6"),
        id="newest-wins",
    ),
    pytest.param([], ("none", ""), id="no-run"),
])
def test_from_runs(rows, expected):
    answer = ReleaseBuild.from_runs(rows)

    assert (answer.state, answer.run) == expected
