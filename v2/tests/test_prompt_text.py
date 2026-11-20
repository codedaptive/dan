from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from prompt_text import prompt_text


def user(content):
    return {"type": "user", "message": {"role": "user", "content": content}}


def test_pasted_delivery_reads_from_the_codeteam_marker():
    record = user('\n\n<pasted_content id="e18f">\n[codeteam] #5443 REQUEST from codeteam to Kong:\nStage 3 review')
    assert prompt_text(record) == "[codeteam] #5443 REQUEST from codeteam to Kong:\nStage 3 review"


def test_other_text_is_stripped_and_text_blocks_are_joined():
    assert prompt_text(user("  /clear \n")) == "/clear"
    assert prompt_text(user([{"type": "text", "text": "one"}, {"type": "image"}, {"type": "text", "text": "two"}])) \
        == "one\ntwo"


def test_tool_results_and_missing_content_read_empty():
    assert prompt_text(user([{"type": "tool_result", "content": "[codeteam] #1 REQUEST"}])) == ""
    assert prompt_text({"type": "user"}) == ""
