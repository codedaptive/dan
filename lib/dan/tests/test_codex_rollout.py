# codechi:test zut
import pytest

from dan.transcripts.read_codex_rollout import read_codex_rollout
from dan.transcripts.codex_rollout import CodexRollout
from dan.transcripts.codex_tokens import CodexTokens
from dan.transcripts.codex_family_tokens import codex_family_tokens


META = b'{"timestamp":"2026-12-23T20:56:32.177Z","type":"session_meta","payload":{"id":"thread-0001","cli_version":"0.179.0","model_provider":"toy-proxy"}}\n'
TURN = b'{"timestamp":"2026-12-23T20:56:32.429Z","type":"turn_context","payload":{"model":"gpt-6.3-astra","effort":"low"}}\n'
OTHER_TURN = b'{"timestamp":"2026-12-23T20:56:47.000Z","type":"turn_context","payload":{"model":"gpt-6.3-other","effort":"high"}}\n'
COUNT1 = (
    b'{"timestamp":"2026-12-23T20:56:45.685Z","type":"event_msg","payload":{"type":"token_count","info":'
    b'{"total_token_usage":{"input_tokens":8765,"cached_input_tokens":7552,"cache_write_input_tokens":0,'
    b'"output_tokens":55,"reasoning_output_tokens":0,"total_tokens":8820},"last_token_usage":'
    b'{"input_tokens":8765,"cached_input_tokens":7552,"cache_write_input_tokens":0,"output_tokens":55,'
    b'"reasoning_output_tokens":0,"total_tokens":8820}},"rate_limits":{"limit_id":"codex","limit_name":null,'
    b'"primary":null,"secondary":null,"credits":null,"individual_limit":null,"spend_control_reached":null,'
    b'"plan_type":null,"rate_limit_reached_type":null}}}\n'
)
COUNT2 = (
    b'{"timestamp":"2026-12-23T20:56:48.080Z","type":"event_msg","payload":{"type":"token_count","info":'
    b'{"total_token_usage":{"input_tokens":17655,"cached_input_tokens":16314,"cache_write_input_tokens":0,'
    b'"output_tokens":79,"reasoning_output_tokens":0,"total_tokens":17734},"last_token_usage":'
    b'{"input_tokens":8890,"cached_input_tokens":8762,"cache_write_input_tokens":0,"output_tokens":24,'
    b'"reasoning_output_tokens":0,"total_tokens":8914}},"rate_limits":{"limit_id":"codex","limit_name":null,'
    b'"primary":null,"secondary":null,"credits":null,"individual_limit":null,"spend_control_reached":null,'
    b'"plan_type":null,"rate_limit_reached_type":null}}}\n'
)
FIRST = CodexTokens(8765, 7552, 0, 55, 0, 8820)
SECOND = CodexTokens(17655, 16314, 0, 79, 0, 17734)
GROWTH = CodexTokens(8890, 8762, 0, 24, 0, 8914)
ROLL = CodexRollout("thread-0001", "0.179.0", "gpt-6.3-astra", "low", SECOND,
                    {"gpt-6.3-astra": SECOND})


def _count(total: bytes) -> bytes:
    return b'{"type":"event_msg","payload":{"type":"token_count","info":{"total_token_usage":' + total + b'}}}\n'


@pytest.mark.parametrize("data, expected", [
    pytest.param(META + TURN + COUNT1 + COUNT2, ROLL, id="fixture"),
    pytest.param(META + TURN + COUNT1 + OTHER_TURN + COUNT2,
                 CodexRollout("thread-0001", "0.179.0", "gpt-6.3-other", "high", SECOND,
                              {"gpt-6.3-astra": FIRST, "gpt-6.3-other": GROWTH}), id="model-growth"),
    pytest.param(META + TURN + COUNT1 + COUNT2 + COUNT2, ROLL, id="unchanged-total"),
    pytest.param(META + TURN + b'{"broken":\n[1,2]\n' + COUNT1 + COUNT2, ROLL, id="malformed-and-nonobject"),
    pytest.param(META + TURN + COUNT1 + b'{"type":"event_msg","payload":{"type":"token_count","info":null}}\n'
                 + COUNT2, ROLL, id="null-info"),
    pytest.param(b"", CodexRollout(None, None, None, None, CodexTokens(), {}), id="empty"),
    pytest.param(META + TURN + _count(b'{"input_tokens":null,"output_tokens":7,"total_tokens":7}'),
                 CodexRollout("thread-0001", "0.179.0", "gpt-6.3-astra", "low", CodexTokens(0, 0, 0, 7, 0, 7),
                              {"gpt-6.3-astra": CodexTokens(0, 0, 0, 7, 0, 7)}), id="null-and-missing-field"),
    pytest.param(META + b'{"type":"turn_context","payload":{"model":[1]}}\n'
                 + _count(b'{"input_tokens":"x","output_tokens":5,"total_tokens":5}'),
                 CodexRollout("thread-0001", "0.179.0", None, None, CodexTokens(0, 0, 0, 5, 0, 5),
                              {"": CodexTokens(0, 0, 0, 5, 0, 5)}), id="wrong-types"),
    pytest.param(META + TURN + COUNT1 + _count(b'5') + COUNT2, ROLL, id="non-object-total"),
    pytest.param(META + COUNT1 + TURN,
                 CodexRollout("thread-0001", "0.179.0", "gpt-6.3-astra", "low", FIRST, {"": FIRST}),
                 id="before-turn"),
])
def test_read_codex_rollout(data, expected):
    assert read_codex_rollout(data) == expected


@pytest.mark.parametrize("family_of, expected", [
    pytest.param(lambda model: "openai", {"openai": CodexTokens(17655, 16314, 0, 79, 0, 17734)},
                 id="same-family"),
    pytest.param(lambda model: {"gpt-6.3-astra": "openai", "gpt-6.3-other": "other"}[model],
                 {"openai": CodexTokens(8765, 7552, 0, 55, 0, 8820),
                  "other": CodexTokens(8890, 8762, 0, 24, 0, 8914)}, id="different-families"),
])
def test_codex_family_tokens(family_of, expected):
    rollout = CodexRollout("thread-0001", "0.179.0", "gpt-6.3-other", "high", SECOND,
                           {"gpt-6.3-astra": FIRST, "gpt-6.3-other": GROWTH})
    assert codex_family_tokens(rollout, family_of) == expected
