from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from multiprocessing import get_context
from types import SimpleNamespace

import pytest

from dan.adapters.files import LocalFiles
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles


def _write_faults(files, clock, path, writer, per_writer):
    from dan.failures.append_fault import append_fault

    for _ in range(per_writer):
        append_fault(files, clock, path, tool="ccjin", version="2.3.1", reason="timeout",
                     folder="x" * 1491 + f"/writer-{writer}", minutes_lost=2.5)


def _disk_writer(args):
    path, writer, per_writer = args
    _write_faults(LocalFiles(), FakeClock(1765000000), path, writer, per_writer)


@pytest.fixture(params=["disk", "memory"])
def fault_log(request, tmp_path):
    clock = FakeClock(1765000000)
    files = LocalFiles() if request.param == "disk" else FakeFiles(tmp_path, clock=clock)
    path = tmp_path / "state" / "code-chi" / "tool-faults.log"

    def run_writers(count, per_writer):
        if request.param == "disk":
            with ProcessPoolExecutor(max_workers=count, mp_context=get_context("spawn")) as pool:
                list(pool.map(_disk_writer, ((path, i, per_writer) for i in range(count))))
        else:
            with ThreadPoolExecutor(max_workers=count) as pool:
                futures = [pool.submit(_write_faults, files, clock, path, i, per_writer) for i in range(count)]
                for future in futures:
                    future.result()

    return SimpleNamespace(files=files, clock=clock, path=path, run_writers=run_writers)
