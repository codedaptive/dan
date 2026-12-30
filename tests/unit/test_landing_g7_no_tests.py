# codechi:test zut
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.checks.g7_empty_selection import g7_empty_selection


@pytest.mark.parametrize(
    "outcome,text",
    [
        pytest.param("FAIL", "test-one: app: no tests\n", id="fail-untouched"),
        pytest.param("PASS", "zone-test: PASS (exit 0); record pass.json\n", id="pass-summary"),
        pytest.param("PASS", "zone-test: NO TESTS (exit 0); record empty.json\n"
                     "zone-test: PASS (exit 0); record pass.json\n", id="mixed-summaries"),
        pytest.param("PASS", "ordinary output\n", id="no-summary-or-no-tests-line"),
    ],
)
def test_g7_no_tests(outcome, text):
    ports = SimpleNamespace(tree_files=Mock(side_effect=AssertionError("unexpected tree lookup")))
    result = {"name": "tests app (.)", "outcome": outcome, "tail": ["existing tail"], "text": text}

    g7_empty_selection(ports, object(), Path("/integration"), result)

    assert result["outcome"] == outcome
    assert result["tail"] == ["existing tail"]
    assert result["text"] == text
    ports.tree_files.assert_not_called()
