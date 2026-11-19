import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from status_counts.lead_traffic import _notification, _rework
from status_counts.lead_traffic import lead_traffic


def test_rework_returns_distinct_send_message_ids_addressed_to_leads():
    record = {"message": {"content": [
        {"type": "tool_use", "name": "SendMessage", "id": "r1", "input": {"to": "lead"}},
        {"type": "tool_use", "name": "SendMessage", "id": "r1", "input": {"to": "lead"}},
        {"type": "tool_use", "name": "SendMessage", "id": "r2", "input": {"to": "other"}},
        {"type": "tool_use", "name": "Agent", "id": "r3", "input": {"to": "lead"}},
        {"type": "text", "name": "SendMessage", "id": "r4", "input": {"to": "lead"}},
        {"type": "tool_use", "name": "SendMessage", "id": "r5", "input": {}},
    ]}}
    assert _rework(record, {"lead"}) == {"r1"}
    assert _rework(record, set()) == set()
    assert _rework({"message": {"content": "not blocks"}}, {"lead"}) == set()


def test_notification_returns_key_only_for_a_lead_task_notification():
    origin = {"uuid": "notice", "origin": {"kind": "task-notification"},
              "message": {"content": "<task-id>  lead \n</task-id>"}}
    tagged = {"message": {"content": "<task-notification><task-id>lead</task-id></task-notification>"}}
    non_lead = {"message": {"content": "<task-notification><task-id>other</task-id></task-notification>"}}
    first_other = {"origin": {"kind": "task-notification"},
                   "message": {"content": "<task-id>other</task-id><task-id>lead</task-id>"}}
    plain = {"message": {"content": "<task-id>lead</task-id>"}}
    assert _notification(origin, 5, {"lead"}) == {("notification", "notice")}
    assert _notification(tagged, 7, {"lead"}) == {("notification", 7)}
    assert _notification(non_lead, 8, {"lead"}) == set()
    assert _notification(first_other, 9, {"lead"}) == set()
    assert _notification(plain, 10, {"lead"}) == set()
    assert _notification({"origin": {"kind": "task-notification"}}, 11, {"lead"}) == set()


START = datetime(2026, 11, 18, 16, tzinfo=timezone.utc)
END = datetime(2026, 11, 18, 17, tzinfo=timezone.utc)


def test_briefs_are_distinct_lead_launches_from_assistant_records_in_window():
    records = [
        {"type": "api-request-blob", "timestamp": "2026-11-18T16:00:00Z", "message": {"content": [{"type": "tool_use", "name": "Agent", "id": "a", "input": {"subagent_type": "request-lead"}}]}},
        {"type": "assistant", "timestamp": "2026-11-18T16:00:00Z", "message": {"content": [{"type": "tool_use", "name": "Agent", "id": "a", "input": {"subagent_type": "request-lead"}}]}},
        {"type": "assistant", "timestamp": "2026-11-18T16:01:00Z", "message": {"content": [{"type": "tool_use", "name": "Agent", "id": "a", "input": {"subagent_type": "request-lead"}}, {"type": "tool_use", "name": "Task", "id": "b", "input": {"subagent_type": "request-lead"}}, {"type": "tool_use", "name": "Agent", "id": "other", "input": {"subagent_type": "coder"}}]}},
        {"type": "assistant", "timestamp": "2026-11-18T15:59:59Z", "message": {"content": [{"type": "tool_use", "name": "Agent", "id": "before", "input": {"subagent_type": "request-lead"}}]}},
        {"type": "assistant", "timestamp": "2026-11-18T17:00:00Z", "message": {"content": [{"type": "tool_use", "name": "Agent", "id": "end", "input": {"subagent_type": "request-lead"}}]}},
        {"type": "attachment", "timestamp": "2026-11-18T16:02:00Z", "message": {"content": [{"type": "tool_use", "name": "Agent", "id": "copy", "input": {"subagent_type": "request-lead"}}]}},
        {"type": "queue-operation", "timestamp": "2026-11-18T16:03:00Z", "message": {"content": [{"type": "tool_use", "name": "Task", "id": "queued", "input": {"subagent_type": "request-lead"}}]}},
        {},
    ]
    assert lead_traffic(records, START, END, set()) == {"briefs": 2, "handbacks": 0, "rework": 0}


def test_async_launch_is_not_handback_but_foreground_result_is():
    records = [
        {"type": "assistant", "timestamp": "2026-11-18T15:59:00Z", "message": {"content": [{"type": "tool_use", "id": "async", "name": "Agent", "input": {"subagent_type": "request-lead"}}, {"type": "tool_use", "id": "foreground", "name": "Task", "input": {"subagent_type": "request-lead"}}, {"type": "tool_use", "id": "text-async", "name": "Agent", "input": {"subagent_type": "request-lead"}}]}},
        {"type": "user", "timestamp": "2026-11-18T16:01:00Z", "message": {"content": [{"type": "tool_result", "tool_use_id": "async", "content": "Async agent launched"}]}, "toolUseResult": {"status": "async_launched", "agentId": "lead-seen"}},
        {"type": "user", "timestamp": "2026-11-18T16:02:00Z", "message": {"content": [{"type": "tool_result", "tool_use_id": "text-async", "content": "Async agent launched: agent xyz"}]}},
        {"type": "user", "timestamp": "2026-11-18T16:03:00Z", "message": {"content": [{"type": "tool_result", "tool_use_id": "foreground", "content": "work complete"}]}},
        {"type": "user", "timestamp": "2026-11-18T16:04:00Z", "message": {"content": [{"type": "tool_result", "tool_use_id": "unrelated", "content": "done"}]}},
    ]
    assert lead_traffic(records, START, END, set()) == {"briefs": 0, "handbacks": 1, "rework": 0}


def test_notifications_count_only_user_leads_once_and_recognize_prior_launches():
    records = [
        {"type": "assistant", "timestamp": "2026-11-18T15:50:00Z", "message": {"content": [{"type": "tool_use", "id": "launch", "name": "Agent", "input": {"subagent_type": "request-lead"}}]}},
        {"type": "user", "timestamp": "2026-11-18T15:51:00Z", "message": {"content": [{"type": "tool_result", "tool_use_id": "launch", "content": "Async agent launched"}]}, "toolUseResult": {"status": "async_launched", "agentId": "seen"}},
        {"type": "api-request-shape", "uuid": "n1", "timestamp": "2026-11-18T16:00:00Z", "origin": {"kind": "task-notification"}, "message": {"content": "<task-notification><task-id>seen</task-id><status>completed</status></task-notification>"}},
        {"type": "user", "uuid": "n1", "timestamp": "2026-11-18T16:00:00Z", "origin": {"kind": "task-notification"}, "message": {"content": "<task-notification>\n<task-id>seen</task-id><status>completed</status></task-notification>"}},
        {"type": "user", "uuid": "n1", "timestamp": "2026-11-18T16:01:00Z", "origin": {"kind": "task-notification"}, "message": {"content": "<task-notification><task-id>seen</task-id></task-notification>"}},
        {"type": "user", "uuid": "n2", "timestamp": "2026-11-18T16:02:00Z", "message": {"content": "<task-notification><task-id>known</task-id><status>completed</status></task-notification>"}},
        {"type": "user", "uuid": "n3", "timestamp": "2026-11-18T16:03:00Z", "origin": {"kind": "task-notification"}, "message": {"content": "<task-notification><task-id>stranger</task-id></task-notification>"}},
        {"type": "attachment", "uuid": "n4", "timestamp": "2026-11-18T16:04:00Z", "origin": {"kind": "task-notification"}, "message": {"content": "<task-notification><task-id>known</task-id></task-notification>"}},
        {"type": "queue-operation", "uuid": "n5", "timestamp": "2026-11-18T16:04:00Z", "message": {"content": "<task-notification><task-id>known</task-id></task-notification>"}},
        {"type": "user", "uuid": "end", "timestamp": "2026-11-18T17:00:00Z", "message": {"content": "<task-notification><task-id>known</task-id></task-notification>"}},
    ]
    assert lead_traffic(records, START, END, {"known"}) == {"briefs": 0, "handbacks": 2, "rework": 0}


def test_rework_counts_distinct_messages_to_known_or_seen_leads_only():
    records = [
        {"type": "assistant", "timestamp": "2026-11-18T15:50:00Z", "message": {"content": [{"type": "tool_use", "name": "Agent", "id": "launch", "input": {"subagent_type": "request-lead"}}]}},
        {"type": "user", "timestamp": "2026-11-18T15:51:00Z", "toolUseResult": {"status": "async_launched", "agentId": "seen"}, "message": {"content": [{"type": "tool_result", "tool_use_id": "launch", "content": "Async agent launched"}]}},
        {"type": "api-request-blob", "timestamp": "2026-11-18T16:00:00Z", "message": {"content": [{"type": "tool_use", "id": "r1", "name": "SendMessage", "input": {"to": "known", "summary": "fix", "message": "Please fix"}}]}},
        {"type": "assistant", "timestamp": "2026-11-18T16:00:00Z", "message": {"content": [{"type": "tool_use", "id": "r1", "name": "SendMessage", "input": {"to": "known", "summary": "fix", "message": "Please fix"}}]}},
        {"type": "assistant", "timestamp": "2026-11-18T16:01:00Z", "message": {"content": [{"type": "tool_use", "id": "r1", "name": "SendMessage", "input": {"to": "known"}}, {"type": "tool_use", "id": "r2", "name": "SendMessage", "input": {"to": "seen"}}, {"type": "tool_use", "id": "r3", "name": "SendMessage", "input": {"to": "stranger"}}]}},
        {"type": "attachment", "timestamp": "2026-11-18T16:02:00Z", "message": {"content": [{"type": "tool_use", "id": "r4", "name": "SendMessage", "input": {"to": "known"}}]}},
        {"type": "queue-operation", "timestamp": "2026-11-18T16:02:00Z", "message": {"content": [{"type": "tool_use", "id": "r5", "name": "SendMessage", "input": {"to": "known"}}]}},
        {"type": "assistant", "timestamp": "2026-11-18T17:00:00Z", "message": {"content": [{"type": "tool_use", "id": "r6", "name": "SendMessage", "input": {"to": "known"}}]}},
    ]
    assert lead_traffic(records, START, END, {"known"}) == {"briefs": 0, "handbacks": 0, "rework": 2}
