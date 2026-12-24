"""The detached mirror job. Its positional arguments are the ordered refspecs."""

import os
import sys
from collections.abc import MutableMapping, Sequence
from functools import partial

from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter
from dan.paths.fault_log import fault_log_path
from dan.scheduler.mirror_job import MirrorJob
from dan.scheduler.mirror_run import mirror_run

MIRROR_PROGRAM = "dan.program.mirror"


def _restore_pythonpath(env: MutableMapping[str, str]) -> None:
    original = env.pop("CT_PYTHONPATH", "")
    if original:
        env["PYTHONPATH"] = original
    else:
        env.pop("PYTHONPATH", None)


def main(argv: Sequence[str], env: MutableMapping[str, str]) -> None:
    say = partial(print, flush=True)
    try:
        job = MirrorJob(env["CT_REPO"], env["CT_REMOTE"], tuple(argv), env["CT_V1"], env["CT_MANIFEST"],
                        float(env["CT_CHILD_S"]), float(env["CT_BUDGET_S"]), env["CT_RECORD"],
                        fault_log_path(env["HOME"]), env["CT_FOLDER"])
        _restore_pythonpath(env)
        mirror_run(ProcAdapter(), LocalFiles(), SystemClock(), job, say)
    except (KeyError, ValueError, OSError) as error:
        say(f"backup: {error}")


if __name__ == "__main__":
    main(sys.argv[1:], os.environ)
