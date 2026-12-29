# codechi:test zut
import pytest

from dan.hooks.review_record.codex_task import codex_task


@pytest.mark.parametrize("line,expected", [
    ('{"type":"session_meta","payload":{"agent_path":"/tmp/counted__widget__12"}}', ("widget", "counted")),
    ('{"type":"session_meta","payload":{"agent_path":"join__hooks_fix"}}', ("hooks_fix", "join")),
    ('{"type":"session_meta","payload":{"agent_path":"resume___widget_"}}', ("_widget_", "resume")),
    ('{"type":"turn_context","payload":{"agent_path":"join__widget"}}', ("", "counted")),
    ('not json', ("", "counted")),
])
def test_codex_task(line, expected):
    assert codex_task(line) == expected
