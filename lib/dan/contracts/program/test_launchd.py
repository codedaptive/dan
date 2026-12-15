"""Use only unique disposable jobs with no login, keepalive or automatic start."""
import plistlib
import subprocess
from uuid import uuid4

import pytest

from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.adapters.launchd import Launchctl
from dan.adapters.proc import ProcAdapter
from dan.contracts.program.services import require_bootstrap, require_domain
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.launchd import FakeLaunchctl
from dan.fakes.proc import FakeProc
from dan.model.jobs import PREFIX, old_label
from dan.model.process import Result


@pytest.fixture(params=["launchctl", "memory"])
def jobs(request, tmp_path):
    real = request.param == "launchctl"
    service = (Launchctl(ProcAdapter(), LocalFiles(), SystemClock(), retry_s=0.05) if real
               else FakeLaunchctl(FakeClock()))
    label = f"{PREFIX}.dan-contract-{uuid4().hex}"

    def publish(name, filename, *, broken=False):
        path = tmp_path / filename
        data = b"bad" if broken else plistlib.dumps({"Label": name, "ProgramArguments": ["/bin/sleep", "15"]})
        if real:
            path.write_bytes(data)
        else:
            service.plists[path] = data
        return path

    return service, label, publish, tmp_path


@pytest.fixture
def domain(jobs):
    service, label, _, _ = jobs
    if isinstance(service, Launchctl):
        require_domain()
    try:
        yield jobs
    finally:
        for name in (label, old_label(label)):
            if service.job_status(name) is not None:
                assert service.unload(name)


@pytest.fixture
def installable(domain):
    """Probe launchd independently of the adapter. A readable GUI domain may refuse bootstrap."""
    service, _, _, folder = domain
    if isinstance(service, Launchctl):
        require_bootstrap(folder)
    return domain


@pytest.fixture
def listing(domain):
    service, label, _, _ = domain
    if isinstance(service, Launchctl):
        result = subprocess.run(["launchctl", "list"], capture_output=True, check=False)
        if result.returncode:
            return service, label, False
    return service, label, True


@pytest.fixture(params=["launchctl", "memory"])
def delayed_job(request, tmp_path):
    """A real adapter over a simulated launchctl, or the in-memory service on the same timeline."""
    def make(delay, timeout=None, *, pending=False):
        clock = FakeClock()
        label = f"{PREFIX}.slow"
        plist = tmp_path / "slow.plist"
        model = FakeLaunchctl(clock, timeout=timeout)
        model.plists[plist] = plistlib.dumps({"Label": label, "ProgramArguments": ["/bin/sleep", "15"]})
        assert model.install(plist).installed
        model.unload_delay = delay
        if pending:
            model.refuse_unload.add(label)
            clock.call_later(delay, lambda: model.loaded.pop(label))
        if request.param == "memory":
            return model, label, clock, plist

        def launchctl(call):
            _, verb, target, *args = call.argv
            name = target.split("/")[-1]
            if verb == "bootstrap":
                assert args == [str(plist)] and label not in model.loaded
                assert model.install(plist).installed
                return 31, Result(0)
            if verb == "bootout":
                if name not in model.loaded or name in model.refuse_unload:
                    return 0, Result(113)
                clock.call_later(delay, lambda: model.loaded.pop(name))
                return 0, Result(0)
            assert verb == "print"
            status = model.job_status(name)
            return 0, Result(int(status is None), (status or "").encode())

        proc = FakeProc(clock)
        proc.programs["launchctl"] = launchctl
        return Launchctl(proc, FakeFiles(clock=clock), clock, timeout=timeout), label, clock, plist

    return make


@pytest.fixture
def runner_command():
    """Inspect the launchctl argv, separate from the queue's selection of a job label."""
    clock = FakeClock()
    proc = FakeProc(clock)
    proc.programs["/bin/launchctl"] = lambda call: (0, Result(0))
    return Launchctl(proc, FakeFiles(clock=clock), clock, uid=501), proc.processes


@pytest.fixture(params=["launchctl", "memory"])
def retry_job(request, tmp_path, errors):
    clock = FakeClock()
    path = tmp_path / "job.plist"
    model = FakeLaunchctl(clock)
    model.plists[path] = plistlib.dumps({"Label": "com.test.sample", "ProgramArguments": ["/bin/true"]})
    if request.param == "memory":
        model.bootstrap_errors = list(errors)
        return model, path, clock

    def bootstrap(call):
        assert call.argv[1:] == ("bootstrap", "gui/501", str(path))
        attempt = len(proc.processes)
        if attempt < len(errors):
            return 0, Result(5, stderr=errors[attempt].encode())
        assert model.install(path).installed
        return 0, Result(0)

    proc = FakeProc(clock)
    proc.programs["launchctl"] = bootstrap
    return Launchctl(proc, FakeFiles(clock=clock), clock, uid=501), path, clock
