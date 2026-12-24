from collections.abc import Container

from dan.buildq.runner.exit_signals import EXIT_SIGNALS


def final_exit_code(code: int, pending: Container[int]) -> int:
    if code < 128:
        return next((128 + signum for signum in EXIT_SIGNALS if signum in pending), code)
    return code
