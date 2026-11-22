#!/opt/homebrew/bin/python3 -u
"""Real stop-hook/transcript/detached-command interaction, including a late reply."""
import pytest


@pytest.mark.parametrize("late,state,given,wanted,check_sent", [
    (None, {"prompted": 1.0}, None, True, True),
    (0.6, {"prompted": 1.0}, None, True, True),
    (5.0, {"prompted": 1.0}, "Ready. Run /compact now.", True, False),
    (None, {}, None, False, False),
    (None, {"prompted": 1.0, "compact_sent": 2.0}, None, False, False),
], ids=["written", "late-transcript", "input-reply", "no-prompt", "sent-once"])
def test_stop_hook(late, state, given, wanted, check_sent, stop_hook):
    called, after = stop_hook(late, state, given)
    assert called is wanted
    if check_sent:
        assert after.get("compact_sent"), after


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
