# codechi:test zut
import pytest

from dan.paths.kept_lines import kept_lines


@pytest.mark.parametrize("text,expected", [
    pytest.param("kept: /t/wo/x 2026-12-23 waits for review", {"/t/wo/x": ("2026-12-23", "waits for review")}, id="one"),
    pytest.param("- kept: /t/wo/x 2026-12-23 reason\nnotes", {}, id="other-lines"),
    pytest.param("kept: /t/wo/x because", {}, id="missing-date"),
    pytest.param("kept: /t/wo/x 2026-12-23 review\nkept: /t/wo/y 2026-12-24 pending", {"/t/wo/x": ("2026-12-23", "review"), "/t/wo/y": ("2026-12-24", "pending")}, id="two"),
])
def test_kept_lines(text, expected):
    assert kept_lines(text) == expected
