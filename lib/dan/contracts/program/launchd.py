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
def stuck_job(request, tmp_path):
    """Bootout acknowledges the request, but the job stays visible until after the deadline."""
    clock = FakeClock()
    label = f"{PREFIX}.slow"
    plist = tmp_path / "slow.plist"
    model = FakeLaunchctl(clock, timeout=1)
    model.plists[plist] = plistlib.dumps({"Label": label, "ProgramArguments": ["/bin/sleep", "15"]})
    assert model.install(plist).installed
    model.unload_delay = 2
    if request.param == "memory":
        return model, label, clock

    def launchctl(call):
        _, verb, target = call.argv
        name = target.split("/")[-1]
        if verb == "bootout":
            clock.call_later(model.unload_delay, lambda: model.loaded.pop(name))
            return 0, Result(0)
        assert verb == "print"
        status = model.job_status(name)
        return 0, Result(int(status is None), (status or "").encode())

    proc = FakeProc(clock)
    proc.programs["launchctl"] = launchctl
    return Launchctl(proc, FakeFiles(clock=clock), clock, timeout=1), label, clock
