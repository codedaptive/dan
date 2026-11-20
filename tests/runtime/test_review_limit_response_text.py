import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share/claude-hooks"))
from review_limit_response_text import response_text


@pytest.mark.parametrize(("response", "expected"), [
    ("FAIL", "FAIL"),
    (["a", "", None, ["b", "c"]], "a\nb\nc"),
    ({"content": [{"type": "text", "text": "FAIL"}, {"type": "text", "text": "x"}], "totalTokens": 5}, "FAIL\nx"),
    ({"content": "PASS", "text": "FAIL"}, "PASS"),
    ({"content": 3, "text": "fallback"}, "fallback"),
    ({"type": "text", "text": "hello"}, "hello"),
    ({"content": [], "text": "fallback"}, ""),
    ({"text": 42}, ""),
    # The shape Claude Code 2.1.328 hands PostToolUse for a foreground agent that reports with SubagentHandback
    # (seen in a probe session): content only points at the handback; the report is handbackReport.text.
    ({"status": "completed", "handback": "send",
      "handbackReport": {"text": "FAIL\nReason: code-wrong", "toolUseId": "toolu_1"},
      "content": [{"type": "text", "text": "This agent's report was delivered to you as a message."}]},
     "FAIL\nReason: code-wrong"),
    ({"handbackReport": {"text": 7}, "content": "PASS"}, "PASS"),
    ({"status": "async_launched", "isAsync": True, "prompt": "Unit: u\nFAIL"}, ""),
    ({"other": "x"}, ""),
    (None, ""),
    (42, ""),
])
def test_response_text_shapes(response, expected):
    assert response_text(response) == expected
