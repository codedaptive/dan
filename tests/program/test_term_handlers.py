# codechi:test zut
import contextlib
import signal
import threading

import pytest

from dan.adapters.term_handlers import term_handlers


def handler(signum, frame):
    pass


def previous(signum, frame):
    pass


@pytest.mark.parametrize("raises", [False, True], ids=["block-returns", "block-raises"])
def test_main_thread_sets_both_handlers_for_the_block_and_restores_them(raises):
    saved = {sig: signal.signal(sig, previous) for sig in (signal.SIGTERM, signal.SIGHUP)}
    try:
        with contextlib.suppress(SystemExit), term_handlers(handler):
            assert signal.getsignal(signal.SIGTERM) is handler
            assert signal.getsignal(signal.SIGHUP) is handler
            if raises:
                raise SystemExit(143)
        assert signal.getsignal(signal.SIGTERM) is previous
        assert signal.getsignal(signal.SIGHUP) is previous
    finally:
        for sig, old in saved.items():
            signal.signal(sig, old)


def test_another_thread_runs_the_block_without_touching_handlers():
    seen = []

    def body():
        with term_handlers(handler):
            seen.append(signal.getsignal(signal.SIGTERM))

    before = signal.getsignal(signal.SIGTERM)
    thread = threading.Thread(target=body)
    thread.start()
    thread.join()
    assert seen == [before]
