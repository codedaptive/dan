# codechi:test zut
import json

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.seat.read_codex_turn import read_codex_turn


@pytest.mark.parametrize("records,tail,expected", [
    pytest.param(None, 400_000, None, id="missing-rollout"),
    pytest.param([
        {"type": "turn_context", "payload": {"model": "gpt-6.3-astra"}},
        {"type": "response_item", "timestamp": "1970-01-01T00:00:10Z", "payload": {
            "type": "message", "role": "user", "content": [{"type": "input_text", "text": "[codeteam] hello"}]}},
        {"type": "event_msg", "payload": {"type": "token_count", "info": {
            "last_token_usage": {"input_tokens": 8732},
            "total_token_usage": {"input_tokens": 8732, "output_tokens": 6, "total_tokens": 8738}},
            "rate_limits": {"limit_id": "codex", "primary": None}}},
        {"type": "event_msg", "payload": {"type": "task_complete", "last_agent_message": "WREN"}},
    ], 400_000, (8732, 10.0, None, "gpt-6.3-astra", "WREN", None,
                  {"limit_id": "codex", "primary": None}), id="complete-with-usage"),
    pytest.param([
        {"type": "turn_context", "payload": {"model": "no-such-model-toy"}},
        {"type": "event_msg", "payload": {"type": "task_complete",
                                           "error": {"message": "unknown provider for model no-such-model-toy"}}},
    ], 400_000, (0, None, "unknown provider for model no-such-model-toy", "no-such-model-toy", "", None, None),
        id="error-without-usage"),
    pytest.param([
        {"type": "event_msg", "payload": {"type": "token_count", "info": {
            "last_token_usage": {"input_tokens": 50}, "total_token_usage": {"total_tokens": 80}, "cost": 0.25}}},
        {"type": "response_item", "payload": {"type": "message", "role": "assistant",
                                             "content": [{"type": "output_text", "text": "Answer text"}]}},
        {"type": "compacted", "payload": {}},
    ], 400_000, (0, None, None, None, "Answer text", 0.25, None), id="explicit-cost-and-compaction"),
    pytest.param([
        {"type": "event_msg", "payload": {"type": "token_count", "info": {
            "last_token_usage": {"input_tokens": 123}}}},
        {"type": "event_msg", "payload": {"type": "item_completed", "item": {"type": "ContextCompaction"}}},
        {"type": "event_msg", "payload": {"type": "token_count", "info": {
            "last_token_usage": {"input_tokens": 7}}}},
    ], 400_000, (7, None, None, None, "", None, None), id="context-after-compaction"),
    pytest.param([
        {"type": "response_item", "timestamp": "1970-01-01T00:00:10Z", "payload": {
            "type": "message", "role": "user", "content": [{"type": "input_text", "text": "[codeteam] old"}]}},
        {"type": "turn_context", "payload": {"model": "new"}},
    ], 60, (0, None, None, "new", "", None, None), id="tail-window"),
    pytest.param([
        {"type": "response_item", "timestamp": "1970-01-01T00:00:20Z", "payload": {
            "type": "message", "role": "assistant", "phase": "final_answer",
            "content": [{"type": "output_text", "text": "Finished"}]}},
        {"type": "event_msg", "timestamp": "1970-01-01T00:00:25Z", "payload": {
            "type": "task_complete", "last_agent_message": "Finished"}},
    ], 400_000, (0, None, None, None, "Finished", None, None, 20.0, 25.0), id="answer-and-turn-end-times"),
    pytest.param([
        {"type": "response_item", "timestamp": "1970-01-01T00:00:20Z", "payload": {
            "type": "message", "role": "assistant", "phase": "commentary",
            "content": [{"type": "output_text", "text": "Working"}]}},
    ], 400_000, (0, None, None, None, "Working", None, None, None, None), id="interim-without-completion"),
    pytest.param([
        {"type": "response_item", "timestamp": "1970-01-01T00:00:20Z", "payload": {
            "type": "message", "role": "assistant", "phase": "final_answer",
            "content": [{"type": "output_text", "text": "Finished"}]}},
    ], 400_000, (0, None, None, None, "Finished", None, None, None, None), id="final-answer-without-completion"),
    pytest.param([
        {"type": "event_msg", "timestamp": "1970-01-01T00:00:25Z", "payload": {"type": "turn_aborted"}},
    ], 400_000, (0, None, None, None, "", None, None, None, 25.0), id="aborted-turn"),
    pytest.param([
        {"type": "response_item", "timestamp": "1970-01-01T00:00:20Z", "payload": {
            "type": "message", "role": "assistant", "phase": "final_answer",
            "content": [{"type": "output_text", "text": "Partial text"}]}},
        {"type": "event_msg", "timestamp": "1970-01-01T00:00:25Z", "payload": {"type": "turn_aborted"}},
    ], 400_000, (0, None, None, None, "Partial text", None, None, None, 25.0), id="answer-then-abort"),
    pytest.param([
        {"type": "event_msg", "timestamp": "1970-01-01T00:00:21Z", "payload": {
            "type": "task_complete", "last_agent_message": "Finished"}},
        {"type": "event_msg", "payload": {"type": "turn_aborted"}},
    ], 400_000, (0, None, None, None, "Finished", None, None, 21.0, 21.0), id="untimed-abort"),
])
def test_read_codex_turn(records, tail, expected):
    files = FakeFiles("/rollouts", clock=FakeClock())
    path = "/rollouts/turn.jsonl"
    if records is not None:
        files.write(path, "\n".join(json.dumps(record) for record in records) + "\n")
    turn = read_codex_turn(files, path, tail=tail)
    if expected is None:
        assert turn is None
        return
    assert turn is not None
    assert (turn.ctx, turn.prompt, turn.error, turn.model, turn.reply, turn.cost, turn.quota) == expected[:7]
    if len(expected) > 7:
        assert (turn.answer_at, turn.turn_end_at) == expected[7:]
