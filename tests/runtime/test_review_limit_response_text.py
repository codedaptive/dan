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
    ({"other": "x"}, ""),
    (None, ""),
    (42, ""),
])
def test_response_text_shapes(response, expected):
    assert response_text(response) == expected
