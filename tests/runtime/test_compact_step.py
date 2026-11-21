import importlib.util
import json
from pathlib import Path

import pytest


HOOKS = Path(__file__).resolve().parents[2] / "share/claude-hooks"
REPORT = "### Learned — true\nFact\n### Learned — false\nNo\n### Completed\nDone\n### Pending\nNext"
REFOCUS = '<command-message>refocus</command-message>\n<command-name>/refocus</command-name>'


@pytest.fixture
def step():
    spec = importlib.util.spec_from_file_location("compact_step_test", HOOKS / "compact_step.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.compact_step


def user(content, **fields):
    return json.dumps({"type": "user", "message": {"role": "user", "content": content}, **fields})


def test_report_after_prompt_requests_handoff(step):
    assert step({"prompted": 1}, REPORT, []) == "handoff"


def test_handoff_is_sent_only_once(step):
    assert step({"prompted": 1, "handoff_sent": 2}, REPORT, []) is None


def test_unprompted_report_does_nothing(step):
    assert step({}, REPORT, []) is None


def test_compact_already_sent_suppresses_report(step):
    assert step({"prompted": 1, "compact_sent": 2}, REPORT, []) is None


@pytest.mark.parametrize("state", [{"prompted": 1}, {"prompted": 1, "handoff_sent": 2}])
def test_compact_request_after_prompt(step, state):
    assert step(state, "Ready. Run /compact now.", []) == "compact"


def test_compact_takes_precedence_over_report_and_typed_refocus(step):
    assert step({"prompted": 1}, REPORT + "\nRun /compact now", [user(REFOCUS)]) == "compact"


def test_unprompted_compact_request_does_nothing(step):
    assert step({}, "Run /compact now", []) is None


def test_compact_already_sent_suppresses_compact_request(step):
    assert step({"prompted": 1, "compact_sent": 2}, "Run /compact now", []) is None


def test_ordinary_reply_does_nothing(step):
    assert step({"prompted": 1}, "Still working on it.", []) is None


@pytest.mark.parametrize("missing", ["Learned — true", "Learned — false", "Completed", "Pending"])
def test_each_report_heading_is_required(step, missing):
    headings = ["Learned — true", "Learned — false", "Completed", "Pending"]
    assert step({"prompted": 1}, "\n".join(h for h in headings if h != missing), []) is None


def test_decorated_headings_are_recognized(step):
    reply = "## **LEARNED – TRUE**:\n  ## **learned - FALSE**:\n# **completed**:\n **PENDING**:"
    assert step({"prompted": 1}, reply, []) == "handoff"


def test_heading_words_in_prose_do_not_form_report(step):
    reply = "I learned — true things and learned — false things.\nI completed the step and pending work remains."
    assert step({"prompted": 1}, reply, []) is None


def test_typed_refocus_before_meta_expansion_suppresses_handoff(step):
    lines = [user(REFOCUS), user([{"type": "text", "text": "Base directory for this skill: refocus"}], isMeta=True)]
    assert step({"prompted": 1}, REPORT, lines) is None


def test_later_codeteam_prompt_overrides_earlier_typed_refocus(step):
    lines = [user(REFOCUS), user("[codeteam] #12 REQUEST refocus")]
    assert step({"prompted": 1}, REPORT, lines) == "handoff"


def test_tool_result_after_codeteam_prompt_is_not_a_typed_prompt(step):
    lines = [user(REFOCUS), user("[codeteam] #12 REQUEST refocus"),
             user([{"type": "tool_result", "content": REFOCUS}])]
    assert step({"prompted": 1}, REPORT, lines) == "handoff"


def test_invalid_sidechain_and_meta_lines_do_not_override_typed_refocus(step):
    lines = [user(REFOCUS), "not json", user("other", isSidechain=True), user("other", isMeta=True)]
    assert step({"prompted": 1}, REPORT, lines) is None
