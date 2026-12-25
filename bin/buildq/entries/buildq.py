import os
import signal
import traceback
from pathlib import Path


def _exit_on_signal(signum, frame):
    raise SystemExit(128 + signum)


def _handle_exit_signals() -> None:
    from dan.buildq.runner.exit_signals import EXIT_SIGNALS
    for signum in EXIT_SIGNALS:
        signal.signal(signum, _exit_on_signal)


def buildq(root: Path, argv: list[str]) -> int:
    _handle_exit_signals()
    from buildq.wiring import LocalQueue
    from buildq.install_service import install_service
    from dan.buildq.runner.exit_signals import EXIT_SIGNALS
    from dan.buildq.runner.final_exit_code import final_exit_code
    from dan.buildq.runner.install import install
    from dan.buildq.runner.main import main

    ports = LocalQueue(root)
    if argv == ["install"]:
        return install_service(install, ports)
    os.chdir("/")
    try:
        code = main(ports, argv)
    except Exception:
        traceback.print_exc()
        code = 1
    signal.pthread_sigmask(signal.SIG_BLOCK, EXIT_SIGNALS)
    return final_exit_code(code, signal.sigpending())
