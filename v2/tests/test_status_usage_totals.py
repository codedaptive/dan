import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from status_counts.usage_totals import usage_totals


START = datetime(2026, 11, 18, 16, tzinfo=timezone.utc)
END = datetime(2026, 11, 18, 17, tzinfo=timezone.utc)


def test_repeated_message_id_counts_once_using_each_fields_largest_value():
    records = [
        {"type": "assistant", "timestamp": "2026-11-18T16:00:00Z", "message": {"id": "msg-1", "content": [{"type": "text", "text": "hello"}], "usage": {"input_tokens": 12, "output_tokens": 3, "cache_read_input_tokens": 8, "cache_creation_input_tokens": 4}}},
        {"type": "assistant", "timestamp": "2026-11-18T16:01:00Z", "message": {"id": "msg-1", "content": [{"type": "tool_use", "id": "t1", "name": "Agent", "input": {}}], "usage": {"input_tokens": 12, "output_tokens": 3, "cache_read_input_tokens": 8, "cache_creation_input_tokens": 4}}},
        {"type": "assistant", "timestamp": "2026-11-18T16:02:00Z", "message": {"id": "msg-1", "content": [{"type": "text", "text": "more"}], "usage": {"input_tokens": 10, "output_tokens": 6, "cache_read_input_tokens": 9, "cache_creation_input_tokens": 2}}},
    ]
    assert usage_totals(records, START, END) == {"input": 12, "output": 6, "cache_read": 9, "cache_write": 4, "calls": 1}


def test_missing_fields_default_to_zero_and_idless_messages_use_uuid():
    records = [
        {"type": "assistant", "uuid": "a", "timestamp": "2026-11-18T16:10:00Z", "message": {"usage": {"input_tokens": 5}}},
        {"type": "assistant", "uuid": "b", "timestamp": "2026-11-18T16:11:00Z", "message": {"usage": {}}},
        {"type": "assistant", "uuid": "c", "timestamp": "2026-11-18T16:12:00Z", "message": {}},
        {"type": "assistant", "uuid": "d", "timestamp": "2026-11-18T16:13:00Z", "message": {"usage": None}},
    ]
    assert usage_totals(records, START, END) == {"input": 5, "output": 0, "cache_read": 0, "cache_write": 0, "calls": 2}


def test_window_is_half_open_and_only_assistant_usage_counts():
    records = [
        {"type": "assistant", "timestamp": "2026-11-18T15:59:59Z", "message": {"id": "before", "usage": {"input_tokens": 100}}},
        {"type": "assistant", "timestamp": "2026-11-18T16:00:00Z", "message": {"id": "start", "usage": {"input_tokens": 7}}},
        {"type": "assistant", "timestamp": "2026-11-18T17:00:00Z", "message": {"id": "end", "usage": {"input_tokens": 100}}},
        {"type": "assistant", "timestamp": "bad", "message": {"id": "bad", "usage": {"input_tokens": 100}}},
        {"type": "user", "timestamp": "2026-11-18T16:20:00Z", "message": {"id": "user", "usage": {"input_tokens": 100}}},
        {"type": "api-request-blob", "timestamp": "2026-11-18T16:20:00Z", "message": {"id": "blob", "usage": {"input_tokens": 100}}},
    ]
    assert usage_totals(records, START, END) == {"input": 7, "output": 0, "cache_read": 0, "cache_write": 0, "calls": 1}


def test_window_usage_returns_only_assistant_usage_in_half_open_window():
    from status_counts.usage_totals import _window_usage

    assert _window_usage(
        {"type": "assistant", "timestamp": "2026-11-18T16:00:00Z", "message": {"usage": {"input_tokens": 7}}},
        START, END,
    ) == {"input_tokens": 7}
    assert _window_usage(
        {"type": "assistant", "timestamp": "2026-11-18T16:30:00Z", "message": {"usage": {}}},
        START, END,
    ) == {}
    assert _window_usage(
        {"type": "assistant", "timestamp": "2026-11-18T17:00:00Z", "message": {"usage": {"input_tokens": 7}}},
        START, END,
    ) is None
    assert _window_usage(
        {"type": "assistant", "timestamp": "2026-11-18T15:59:59Z", "message": {"usage": {"input_tokens": 7}}},
        START, END,
    ) is None
    assert _window_usage(
        {"type": "user", "timestamp": "2026-11-18T16:30:00Z", "message": {"usage": {"input_tokens": 7}}},
        START, END,
    ) is None
    assert _window_usage(
        {"type": "assistant", "timestamp": "2026-11-18T16:30:00Z", "message": {"usage": "invalid"}},
        START, END,
    ) is None
    assert _window_usage(
        {"type": "assistant", "timestamp": "bad", "message": {"usage": {"input_tokens": 7}}},
        START, END,
    ) is None
