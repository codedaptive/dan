# codechi:test zut
import pytest

from dan.transcripts.codex_tool_call import CodexToolCall
from dan.transcripts.codex_turn import CodexTurn
from dan.transcripts.read_codex_turn import read_codex_turn


@pytest.mark.parametrize("data, expected", [
    pytest.param(
        b'{"type":"event_msg","payload":{"type":"token_count","info":'
        b'{"total_token_usage":{"total_tokens":8820},"last_token_usage":{"total_tokens":8820}}}}\n'
        b'{"type":"event_msg","payload":{"type":"token_count","info":'
        b'{"total_token_usage":{"total_tokens":17734},"last_token_usage":{"total_tokens":8914}}}}\n'
        b'{"type":"event_msg","payload":{"type":"token_count","info":'
        b'{"total_token_usage":{"total_tokens":20000}}}}\n',
        CodexTurn(8914, "", ()), id="newest-last-token-usage",
    ),
    pytest.param(
        b'{"type":"response_item","payload":{"type":"message","role":"assistant","content":'
        b'[{"type":"output_text","text":"Hello","annotations":[]}],"phase":"final_answer"}}\n',
        CodexTurn(None, "Hello", ()), id="no-token-count",
    ),
    pytest.param(
        b'{"type":"response_item","payload":{"type":"message","role":"user","content":'
        b'[{"type":"input_text","text":"First"}]}}\n'
        b'{"type":"response_item","payload":{"type":"message","role":"assistant","content":'
        b'[{"type":"output_text","text":"Old reply"}]}}\n'
        b'{"type":"response_item","payload":{"type":"function_call","name":"old",'
        b'"arguments":"{}","call_id":"call_1"}}\n'
        b'{"type":"response_item","payload":{"type":"message","role":"user","content":'
        b'[{"type":"input_text","text":"Next"}]}}\n'
        b'{"type":"response_item","payload":{"type":"message","role":"assistant","content":'
        b'[{"type":"output_text","text":"New reply"}]}}\n'
        b'{"type":"response_item","payload":{"type":"function_call","name":"new",'
        b'"arguments":"{}","call_id":"call_2"}}\n',
        CodexTurn(None, "New reply", (CodexToolCall("new", {}, ""),)), id="after-last-user",
    ),
    pytest.param(
        b'{"broken":\n[1,2]\n'
        b'{"type":"response_item","payload":{"type":"message","role":"assistant","content":'
        b'[{"type":"output_text","text":"Earlier"}]}}\n'
        b'{"type":"response_item","payload":{"type":"message","role":"assistant","content":'
        b'[{"type":"output_text","text":"Hello","annotations":[]},'
        b'{"type":"output_text","text":"world","annotations":[]}],"phase":"final_answer"}}\n'
        b'{"type":"response_item","payload":{"type":"message","role":"assistant","content":'
        b'[{"type":"output_text","text":"   "}]}}\n',
        CodexTurn(None, "Hello world", ()), id="last-nonblank-multipart-reply",
    ),
    pytest.param(
        b'{"type":"response_item","payload":{"type":"function_call","name":"exec_command",'
        b'"arguments":"{\\"cmd\\":\\"git push\\"}","call_id":"call_1"}}\n'
        b'{"type":"response_item","payload":{"type":"function_call","namespace":"mcp__moot",'
        b'"name":"moot_file_memory","arguments":"{\\"title\\":\\"note\\"}","call_id":"call_2"}}\n',
        CodexTurn(None, "", (
            CodexToolCall("exec_command", {"cmd": "git push"}, ""),
            CodexToolCall("mcp__moot__moot_file_memory", {"title": "note"}, ""),
        )), id="function-calls-and-namespace",
    ),
    pytest.param(
        b'{"type":"response_item","payload":{"type":"custom_tool_call","call_id":"call_2",'
        b'"name":"exec","input":"text(await tools.exec_command({cmd:`ls`}))\\n"}}\n',
        CodexTurn(None, "", (CodexToolCall("exec", {}, "text(await tools.exec_command({cmd:`ls`}))\n"),)),
        id="custom-tool-text",
    ),
    pytest.param(b"", CodexTurn(None, "", ()), id="empty"),
])
def test_read_codex_turn(data, expected):
    assert read_codex_turn(data) == expected
