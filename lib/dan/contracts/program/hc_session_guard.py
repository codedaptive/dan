from collections.abc import Mapping


def hc_session_guard(env: Mapping[str, str]) -> None:
    assert env["HC_SESSION"].startswith("dan-")
