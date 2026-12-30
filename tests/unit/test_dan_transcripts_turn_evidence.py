# codechi:test zut
from datetime import datetime, timezone

import pytest

from dan.transcripts.turn_evidence import turn_evidence


SINCE = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
LATER = datetime(2026, 1, 1, 10, 0, 2, tzinfo=timezone.utc)
CODEX_OLD = b'{"timestamp":"2026-01-01T09:59:59Z","type":"event_msg","payload":{"type":"task_started"}}\n'
CODEX_START = b'{"timestamp":"2026-01-01T10:00:00Z","type":"event_msg","payload":{"type":"task_started"}}\n'
CODEX_LATER = b'{"timestamp":"2026-01-01T10:00:02Z","type":"event_msg","payload":{"type":"task_started"}}\n'
CODEX_END = b'{"timestamp":"2026-01-01T10:00:01Z","type":"event_msg","payload":{"type":"task_complete"}}\n'
CODEX_ERROR = b'{"timestamp":"2026-01-01T10:00:01Z","type":"event_msg","payload":{"type":"task_complete","error":"failed"}}\n'
CODEX_ABORT = b'{"timestamp":"2026-01-01T10:00:01Z","type":"event_msg","payload":{"type":"turn_aborted","reason":"interrupted"}}\n'
CODEX_LATER_END = b'{"timestamp":"2026-01-01T10:00:03Z","type":"event_msg","payload":{"type":"task_complete"}}\n'
CLAUDE_OLD = b'{"timestamp":"2026-01-01T09:59:59Z","type":"user","message":{"role":"user","content":"old"}}\n'
CLAUDE_START = b'{"timestamp":"2026-01-01T10:00:00Z","type":"user","message":{"role":"user","content":[{"type":"text","text":"work"}]}}\n'
CLAUDE_LATER = b'{"timestamp":"2026-01-01T10:00:02Z","type":"user","message":{"role":"user","content":"next"}}\n'
CLAUDE_END = b'{"timestamp":"2026-01-01T10:00:01Z","type":"system","subtype":"turn_duration"}\n'
CLAUDE_LATER_END = b'{"timestamp":"2026-01-01T10:00:03Z","type":"system","subtype":"stop_hook_summary"}\n'
CLAUDE_ERROR = b'{"timestamp":"2026-01-01T10:00:01Z","type":"assistant","isApiErrorMessage":true,"message":{"role":"assistant","content":[{"type":"text","text":"API Error"}]}}\n'
CLAUDE_ABORT = b'{"timestamp":"2026-01-01T10:00:01Z","type":"user","message":{"role":"user","content":"[Request interrupted by user]"}}\n'
CLAUDE_ABORT_LATER = b'{"timestamp":"2026-01-01T10:00:03Z","type":"user","message":{"role":"user","content":"[Request interrupted by user]"}}\n'
CLAUDE_SLASH = b'{"timestamp":"2026-01-01T10:00:00Z","type":"user","message":{"role":"user","content":"<command-name>/clear</command-name>"}}\n'
CLAUDE_SIDECHAIN = b'{"timestamp":"2026-01-01T10:00:00Z","type":"user","isSidechain":true,"message":{"role":"user","content":"side task"}}\n'


@pytest.mark.parametrize(
    ("transcript", "since", "status", "started_at"),
    [
        pytest.param(CODEX_START + CODEX_END, SINCE, "completed", SINCE, id="codex-cutoff-completed"),
        pytest.param(CODEX_START + CODEX_ERROR, SINCE, "completed", SINCE, id="codex-error-completed"),
        pytest.param(CODEX_OLD + CODEX_END, SINCE, "none", None, id="codex-prior-excluded"),
        pytest.param(CODEX_OLD + CODEX_END + CODEX_LATER + CODEX_LATER_END, SINCE, "completed", LATER, id="codex-first-qualifying"),
        pytest.param(CODEX_START + CODEX_ABORT + CODEX_LATER + CODEX_LATER_END, SINCE, "aborted", SINCE, id="codex-abort-before-later-success"),
        pytest.param(CODEX_START + CODEX_LATER + CODEX_LATER_END, SINCE, "none", SINCE, id="codex-unfinished-before-later-success"),
        pytest.param(CLAUDE_START + CLAUDE_END, SINCE, "completed", SINCE, id="claude-cutoff-turn-duration"),
        pytest.param(CODEX_END + CLAUDE_LATER + CLAUDE_LATER_END, SINCE, "completed", LATER, id="orphan-codex-end-before-claude"),
        pytest.param(CLAUDE_OLD + CLAUDE_END, SINCE, "none", None, id="claude-prior-excluded"),
        pytest.param(CLAUDE_OLD + CLAUDE_END + CLAUDE_LATER + CLAUDE_LATER_END, SINCE, "completed", LATER, id="claude-first-qualifying-stop-hook"),
        pytest.param(CLAUDE_START + CLAUDE_ERROR, SINCE, "completed", SINCE, id="claude-api-error"),
        pytest.param(
            CLAUDE_START + CLAUDE_ERROR
            + b'{"timestamp":"2026-01-01T10:00:02Z","type":"assistant","message":{"role":"assistant","model":"claude-sonnet-4-5","content":"recovered"}}\n'
            + CLAUDE_ABORT_LATER,
            SINCE, "aborted", SINCE, id="claude-error-retry-interrupted",
        ),
        pytest.param(CLAUDE_START + CLAUDE_ABORT + CLAUDE_LATER + CLAUDE_LATER_END, SINCE, "aborted", SINCE, id="claude-interrupted-before-later-success"),
        pytest.param(CLAUDE_START, SINCE, "none", SINCE, id="claude-unfinished"),
        pytest.param(CLAUDE_SLASH + CLAUDE_LATER + CLAUDE_LATER_END, SINCE, "completed", LATER, id="claude-local-command-excluded"),
        pytest.param(CLAUDE_SIDECHAIN + CLAUDE_LATER + CLAUDE_LATER_END, SINCE, "completed", LATER, id="claude-sidechain-excluded"),
        pytest.param(CLAUDE_START + b'{"type":"system","subtype":"turn_duration","isSidechain":true}\n', SINCE, "none", SINCE, id="claude-sidechain-completion-ignored"),
        pytest.param(b'{"timestamp":"2026-01-01T10:00:00Z","type":"user","message":{"role":"user","content":[{"type":"tool_result","content":"result"}]}}\n' + CLAUDE_LATER + CLAUDE_LATER_END, SINCE, "completed", LATER, id="claude-tool-result-not-start"),
        pytest.param(b'{"timestamp":"2026-01-01T10:00:00Z","type":"user","message":{"role":"user","content":[{"type":"tool_result","content":"result"},{"type":"text","text":"work"}]}}\n' + CLAUDE_END, SINCE, "completed", SINCE, id="claude-tool-result-with-text-start"),
        pytest.param(CLAUDE_OLD + b'{"timestamp":"2026-01-01T10:00:00Z","type":"user","isMeta":true,"message":{"role":"user","content":"skill expansion"}}\n' + CLAUDE_END, SINCE, "none", None, id="claude-meta-after-stale-start"),
        pytest.param(CLAUDE_START + b'{"timestamp":"2026-01-01T10:00:01Z","type":"user","message":{"role":"user","content":"<task-notification>done</task-notification>"}}\n' + CLAUDE_END, SINCE, "completed", SINCE, id="claude-notification-continues-turn"),
        pytest.param(CLAUDE_START + b'{"timestamp":"2026-01-01T10:00:01Z","type":"user","message":{"role":"user","content":[{"type":"text","text":"[SYSTEM NOTIFICATION - NOT USER INPUT]"},{"type":"text","text":"<task-notification>done</task-notification>"}]}}\n' + CLAUDE_END, SINCE, "completed", SINCE, id="claude-split-notice-continues-turn"),
        pytest.param(CLAUDE_START + b'{"timestamp":"2026-01-01T10:00:01Z","type":"user","message":{"role":"user","content":"[SYSTEM NOTIFICATION - NOT USER INPUT]\\n<task-notification>\\n<task-id>bopk012pa</task-id>\\n<tool-use-id>toolu_X</tool-use-id>\\n<status>completed</status>\\n</task-notification>"}}\n' + CLAUDE_END, SINCE, "completed", SINCE, id="claude-system-notification-continues-turn"),
        pytest.param(b"", SINCE, "none", None, id="empty"),
        pytest.param(b"not json\n{garbled\n", SINCE, "none", None, id="garbled"),
        pytest.param(b"", datetime(2026, 1, 1, 10, 0, 0), ValueError, None, id="naive-since"),
    ],
)
def test_turn_evidence(transcript, since, status, started_at):
    if status is ValueError:
        with pytest.raises(ValueError):
            turn_evidence(transcript, since=since)
    else:
        evidence = turn_evidence(transcript, since=since)
        assert evidence.status == status
        assert evidence.turn_started_at == started_at


CLAUDE_DELIVERY = b'{"timestamp":"2026-01-01T10:00:00Z","type":"user","message":{"role":"user","content":"work [delivery target]"}}\n'
CLAUDE_DELIVERY_LATER = b'{"timestamp":"2026-01-01T10:00:02Z","type":"user","message":{"role":"user","content":"work [delivery target]"}}\n'
CLAUDE_DELIVERY_LAST = b'{"timestamp":"2026-01-01T10:00:04Z","type":"user","message":{"role":"user","content":"work [delivery target]"}}\n'
CLAUDE_OTHER_LATER = b'{"timestamp":"2026-01-01T10:00:02Z","type":"user","message":{"role":"user","content":"work [delivery other]"}}\n'
CLAUDE_NOTICE_DELIVERY = b'{"timestamp":"2026-01-01T10:00:00Z","type":"user","message":{"role":"user","content":[{"type":"text","text":"[SYSTEM NOTIFICATION - NOT USER INPUT] <task-notification>finished</task-notification>"},{"type":"text","text":"work [delivery target]"}]}}\n'
CLAUDE_END_LAST = b'{"timestamp":"2026-01-01T10:00:05Z","type":"system","subtype":"turn_duration"}\n'
CLAUDE_NON_TRAILING = b'{"timestamp":"2026-01-01T10:00:00Z","type":"user","message":{"role":"user","content":"work [delivery target] more text"}}\n'
CODEX_DELIVERY = b'{"timestamp":"2026-01-01T10:00:03Z","type":"response_item","payload":{"type":"message","role":"user","content":[{"type":"input_text","text":"work [delivery target]"}]}}\n'
CODEX_DELIVERY_END = b'{"timestamp":"2026-01-01T10:00:04Z","type":"event_msg","payload":{"type":"task_complete"}}\n'
RECOVERY_START = b'{"type":"user","isMeta":false,"timestamp":"2026-12-30T03:02:10.876Z","message":{"role":"user","content":"<command-message>seat-resume</command-message>\\n<command-name>/seat-resume</command-name>\\n<command-args>writer [delivery proof-1229-2102]</command-args>"}}\n'
RECOVERY_META = b'{"type":"user","isMeta":true,"timestamp":"2026-12-30T03:02:10.876Z","message":{"role":"user","content":[{"type":"text","text":"writer [delivery proof-1229-2102]"}]}}\n'
RECOVERY_CAPTURE_META = (
    b'{"type":"user","isMeta":true,"timestamp":"2026-12-30T03:02:10.876Z","message":{"role":"user","content":[{"type":"text","text":"'
    b'Base directory for this skill: /Users/bob/devlop/team-dan2x/creator/seat-resume-proof-1229/.claude/skills/seat-resume\\n\\n'
    b'Recover the current seat in this turn. The first argument alone identifies the seat: `writer`. The full input `writer [delivery proof-1229-2102]` may end with a delivery marker in brackets. Preserve the marker in the starting record. Never include it in the seat name or any handoff command. Use only the current team\'s authorized records for your own seat.\\n\\n'
    b'1. Read the product mission in the charter.\\n'
    b'2. Use the exact binary and manifest supplied by your role to run `codeteam2 handoff <manifest> --read`. TeamMemory owns the single handoff. Never interpret the argument as a memory ID or read a handoff file under Dan 2.x.\\n'
    b'3. With a MOOT backend, retrieve this seat\'s recent journal and relevant work history and decisions.\\n'
    b'4. For missing, unreadable or stale handoff information relative to the last recorded turn, or failed recall, consult the newest authorized prior local transcript for this same team and seat. Name the source used. Continue from available records if a source is missing.\\n'
    b'5. Reconcile the mission and open work against current instructions, specification, checkout, and records. State what newer evidence superseded. Preserve holds, freezes and pending questions. Do not repeat prior sends, filings, answers or landings.\\n'
    b'6. End the recovery turn with the next unfinished action identified. The scheduler handles queued mail after observed completion. Apply newer mail before resuming work. Do not poll, send an acknowledgment or create an additional approval step.\\n'
    b'"}]}}\n'
)
RECOVERY_AT = datetime(2026, 12, 30, 3, 2, 10, 876000, tzinfo=timezone.utc)
RECOVERY_SELECT = {"delivery_id": "proof-1229-2102"}
RECOVERY_END = b'{"timestamp":"2026-12-30T03:02:11.876Z","type":"system","subtype":"turn_duration"}\n'
RECOVERY_ABORT = b'{"timestamp":"2026-12-30T03:02:11.876Z","type":"user","message":{"role":"user","content":"[Request interrupted by user]"}}\n'


@pytest.mark.parametrize(
    ("transcript", "selectors", "status", "started_at"),
    [
        pytest.param(CLAUDE_DELIVERY + CLAUDE_END, {"delivery_id": "target"}, "completed", SINCE, id="claude-match"),
        pytest.param(CLAUDE_NOTICE_DELIVERY + CLAUDE_END, {"delivery_id": "target"}, "completed", SINCE, id="claude-notice-and-delivery"),
        pytest.param(CODEX_LATER + CODEX_DELIVERY + CODEX_DELIVERY_END, {"delivery_id": "target"}, "completed", LATER, id="codex-task-start-before-message"),
        pytest.param(CLAUDE_OLD + CLAUDE_END + CLAUDE_OTHER_LATER + CLAUDE_LATER_END + CLAUDE_DELIVERY_LAST + CLAUDE_END_LAST, {"delivery_id": "target"}, "completed", datetime(2026, 1, 1, 10, 0, 4, tzinfo=timezone.utc), id="unrelated-turn-in-between"),
        pytest.param(CLAUDE_NON_TRAILING + CLAUDE_END + CLAUDE_OTHER_LATER + CLAUDE_LATER_END, {"delivery_id": "target"}, "none", None, id="missing-trailing-marker"),
        pytest.param(CLAUDE_DELIVERY + CLAUDE_END + CLAUDE_DELIVERY_LATER + CLAUDE_LATER_END, {"delivery_id": "target"}, "none", None, id="duplicate-distinct-turns"),
        pytest.param(CLAUDE_OLD + CLAUDE_END + CLAUDE_DELIVERY_LATER + CLAUDE_ABORT_LATER, {"delivery_id": "target"}, "aborted", LATER, id="matched-turn-aborted"),
        pytest.param(b"", {"since": SINCE, "delivery_id": "target"}, ValueError, None, id="both-selectors"),
        pytest.param(b"", {}, ValueError, None, id="neither-selector"),
        pytest.param(RECOVERY_START + RECOVERY_CAPTURE_META + RECOVERY_END, RECOVERY_SELECT, "completed", RECOVERY_AT, id="recovery-command-args-completed"),
        pytest.param(RECOVERY_START + RECOVERY_CAPTURE_META + RECOVERY_ABORT, RECOVERY_SELECT, "aborted", RECOVERY_AT, id="recovery-command-args-aborted"),
        pytest.param(RECOVERY_START + RECOVERY_CAPTURE_META, RECOVERY_SELECT, "none", RECOVERY_AT, id="recovery-command-args-unfinished"),
        pytest.param(RECOVERY_START.replace(b"proof-1229-2102", b"other") + RECOVERY_META + RECOVERY_END, RECOVERY_SELECT, "none", None, id="recovery-command-args-wrong-id-meta-cannot-match"),
        pytest.param(RECOVERY_START.replace(b"]</command-args>", b"] extra</command-args>") + RECOVERY_META + RECOVERY_END, RECOVERY_SELECT, "none", None, id="recovery-command-args-extra-text"),
        pytest.param(RECOVERY_START.replace(b"]</command-args>", b"] </command-args>") + RECOVERY_META + RECOVERY_END, RECOVERY_SELECT, "none", None, id="recovery-command-args-trailing-space"),
        pytest.param(RECOVERY_START.replace(b"writer [delivery proof-1229-2102]", b"[delivery proof-1229-2102] writer") + RECOVERY_META + RECOVERY_END, RECOVERY_SELECT, "none", None, id="recovery-command-args-non-trailing"),
        pytest.param(RECOVERY_START.replace(b"writer [delivery proof-1229-2102]</command-args>", b"writer</command-args> [delivery proof-1229-2102]") + RECOVERY_META + RECOVERY_END, RECOVERY_SELECT, "none", None, id="recovery-command-args-outside-args"),
        pytest.param(RECOVERY_START.replace(b"</command-args>", b"</command-args> trailing record text") + RECOVERY_CAPTURE_META + RECOVERY_END, RECOVERY_SELECT, "completed", RECOVERY_AT, id="recovery-command-args-text-after-args"),
        pytest.param(RECOVERY_START + RECOVERY_META + RECOVERY_END + RECOVERY_START.replace(b"03:02:10.876Z", b"03:02:12.876Z") + RECOVERY_META + RECOVERY_END.replace(b"03:02:11.876Z", b"03:02:13.876Z"), RECOVERY_SELECT, "none", None, id="recovery-command-args-duplicate-turns"),
    ],
)
def test_turn_evidence_delivery(transcript, selectors, status, started_at):
    if status is ValueError:
        with pytest.raises(ValueError):
            turn_evidence(transcript, **selectors)
    else:
        evidence = turn_evidence(transcript, **selectors)
        assert evidence.status == status
        assert evidence.turn_started_at == started_at


@pytest.mark.parametrize(
    ("transcript", "api_error"),
    [
        pytest.param(CLAUDE_START + CLAUDE_ERROR, True, id="recovery-command-args-api-plain-claude-error-last"),
        pytest.param(CLAUDE_START + b'{"type":"assistant","message":{"role":"assistant","content":"done"}}\n' + CLAUDE_END, False, id="recovery-command-args-api-plain-claude-normal-end"),
        pytest.param(CLAUDE_START + CLAUDE_ERROR + b'{"type":"assistant","message":{"role":"assistant","content":"recovered"}}\n' + CLAUDE_END, False, id="recovery-command-args-api-plain-claude-error-then-normal"),
        pytest.param(CODEX_START + CODEX_ERROR, False, id="recovery-command-args-api-codex"),
        pytest.param(
            CLAUDE_START
            + CLAUDE_ERROR
            + b'{"type":"assistant","message":{"role":"assistant","model":"<synthetic>","content":"synthetic text"}}\n'
            + CLAUDE_END,
            True, id="synthetic_no_clear_after_api_error_without_command",
        ),
        pytest.param(
            CLAUDE_START
            + CLAUDE_ERROR
            + b'{"type":"assistant","message":{"role":"assistant","model":"claude-sonnet-4-5","content":"recovered"}}\n'
            + b'{"type":"assistant","message":{"role":"assistant","model":"<synthetic>","content":"synthetic text"}}\n'
            + CLAUDE_END,
            False, id="synthetic_no_clear_after_real_model_retry",
        ),
        pytest.param(
            CLAUDE_START
            + CLAUDE_ERROR.replace(b'"role":"assistant"', b'"role":"assistant","model":"<synthetic>"')
            + b'{"timestamp":"2026-01-01T10:00:02Z","type":"user","message":{"role":"user","content":"<command-name>/clear</command-name>"}}\n'
            + b'{"timestamp":"2026-01-01T10:00:02Z","type":"assistant","message":{"role":"assistant","model":"<synthetic>","content":"local command output"}}\n'
            + b'{"timestamp":"2026-01-01T10:00:02Z","type":"user","message":{"role":"user","content":"<command-name>/clear</command-name>"}}\n'
            + b'{"timestamp":"2026-01-01T10:00:02Z","type":"user","message":{"role":"user","content":"<local-command-stdout>cleared</local-command-stdout>"}}\n'
            + b'{"timestamp":"2026-01-01T10:00:02Z","type":"assistant","message":{"role":"assistant","model":"<synthetic>","content":"local command output"}}\n'
            + CLAUDE_LATER_END,
            True, id="api-error-scope-local-synthetic-after-error",
        ),
        pytest.param(
            CLAUDE_START
            + b'{"timestamp":"2026-01-01T10:00:02Z","type":"user","message":{"role":"user","content":"<command-name>/clear</command-name>"}}\n'
            + b'{"timestamp":"2026-01-01T10:00:02Z","type":"assistant","message":{"role":"assistant","model":"<synthetic>","content":"local command output"}}\n'
            + CLAUDE_LATER_END,
            False, id="api-error-scope-local-synthetic-without-error",
        ),
        pytest.param(
            CLAUDE_START
            + CLAUDE_ERROR.replace(b'"role":"assistant"', b'"role":"assistant","model":"<synthetic>"')
            + b'{"timestamp":"2026-01-01T10:00:02Z","type":"user","message":{"role":"user","content":"<command-name>/clear</command-name>"}}\n'
            + b'{"timestamp":"2026-01-01T10:00:02Z","type":"assistant","message":{"role":"assistant","model":"claude-sonnet-4-5","content":"<command-name>/clear</command-name> recovered"}}\n'
            + CLAUDE_LATER_END,
            False, id="api-error-scope-command-like-model-retry-before-completion",
        ),
        pytest.param(
            CLAUDE_START
            + CLAUDE_ERROR.replace(b'"role":"assistant"', b'"role":"assistant","model":"<synthetic>"')
            + CLAUDE_END
            + b'{"timestamp":"2026-01-01T10:00:02Z","type":"assistant","message":{"role":"assistant","model":"claude-sonnet-4-5","content":"later reply"}}\n',
            True, id="api-error-scope-model-reply-after-completion",
        ),
    ],
)
def test_turn_evidence_recovery_api_error(transcript, api_error):
    evidence = turn_evidence(transcript, since=SINCE)
    assert evidence.status == "completed"
    assert evidence.turn_started_at == SINCE
    assert getattr(evidence, "api_error", None) is api_error
