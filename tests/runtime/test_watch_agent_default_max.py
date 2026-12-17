# codechi:test zut
"""Prove watch-agent's default wait limit.

WatchAgent.default_max uses the Bash limit less a minute, with a 30 second floor
and a 540 second default when no limit is set (Bob's decision of 2026-11-05).
"""


def test_default_max_is_one_minute_less_than_bash_limit(watch_agent):
    watch_agent.ports.env["BASH_DEFAULT_TIMEOUT_MS"] = "1800000"
    assert watch_agent.default_max() == 1740


def test_default_max_without_bash_limit_is_540(watch_agent):
    assert watch_agent.default_max() == 540


def test_default_max_has_a_30_second_floor(watch_agent):
    watch_agent.ports.env["BASH_DEFAULT_TIMEOUT_MS"] = "60000"
    assert watch_agent.default_max() == 30
