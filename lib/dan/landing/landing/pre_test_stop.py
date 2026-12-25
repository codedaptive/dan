import re
import signal

from dan.landing.landing.outcomes import TESTS_RAN

_SUMMARY_EXIT = re.compile(r"^\s*zone-test: [A-Z]+(?: [A-Z]+)* \(exit (-?\d+)", re.M)
_TIMEOUT = 124
_SHELL_SIGNAL = range(129, 193)


def pre_test_stop(outcome: str, rc: int, text: str) -> str | None:
    """The runner fault of a failed step that was stopped before any test ran, naming its exit code and signal;
    None for any other step."""
    if outcome not in ("FAIL", "HUNG") or TESTS_RAN.search(text):
        return None
    code = _stop_code(outcome, rc, text)
    if code is None:
        return None
    return f"runner fault: the step stopped before any test ran (exit {code}, {_cause(code)}); no squash blamed"


def _stop_code(outcome: str, rc: int, text: str) -> int | None:
    summaries = _SUMMARY_EXIT.findall(text)
    for code in (rc, *map(int, summaries[-1:])):
        if code < 0 or code == _TIMEOUT or code in _SHELL_SIGNAL:
            return code
    return rc if outcome == "HUNG" else None


def _cause(code: int) -> str:
    if code >= 0 and code not in _SHELL_SIGNAL:
        return "timed out or stopped by a watch"
    number = -code if code < 0 else code - 128
    try:
        return f"killed by {signal.Signals(number).name}"
    except ValueError:
        return f"killed by signal {number}"
