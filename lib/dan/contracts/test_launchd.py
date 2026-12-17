# codechi:test zit
"""Installation, discovery and retirement of disposable jobs."""
from pathlib import Path

import pytest

from dan.model.errors import LaunchdError
from dan.model.jobs import OLD_PREFIX, old_label
from dan.model.queue import ReinstallResult


def test_installed_plists(jobs):
    service, label, publish, folder = jobs
    old = old_label(label)
    assert not service.old_job_installed(label, folder)
    second = publish(old, "b.plist")
    first = publish(old, "a.plist")
    publish(label, "current.plist")
    publish(old, "broken.plist", broken=True)
    assert service.old_job_installed(label, folder)
    assert service.old_job_present(label, folder)
    assert service.installed_jobs(OLD_PREFIX, folder, Path("/bin/sleep")) == [(old, first), (old, second)]
    assert not service.installed_jobs(OLD_PREFIX, folder, Path("/bin/false"))
    with pytest.raises(LaunchdError):
        service.old_job_installed("other.job", folder)


def test_job_lifecycle(installable):
    service, label, publish, _ = installable
    plist = publish(label, "job.plist")
    assert service.install(plist) == ReinstallResult(True)
    assert label in service.list_jobs() and service.job_status(label) is not None
    assert service.start_queue(label, {}).returncode == 0
    service.kickstart(label)
    assert "pid =" in service.job_status(label)
    service.kickstart(label, restart=True)
    assert "pid =" in service.job_status(label)
    assert service.reinstall(label, plist).installed
    assert service.unload(label)
    assert service.job_status(label) is None and label not in service.list_jobs()


def test_retire_on_reinstall(installable):
    service, label, publish, folder = installable
    old = old_label(label)
    publish(old, f"{old}.plist", broken=True)
    publish(old, "other.plist")
    current = publish(label, "current.plist")
    assert service.old_job_present(label, folder)
    assert service.reinstall(label, current).installed
    assert not service.old_job_present(label, folder)
    assert service.retire_old_label(label, folder)
    assert service.job_status(label) is not None


def test_absent_job(domain):
    service, label, _, folder = domain
    assert service.unload(label)
    assert service.job_status(label) is None
    with pytest.raises(LaunchdError):
        service.kickstart(label)
    result = service.reinstall(label, folder / "missing.plist")
    assert not result.installed and result.reason.startswith("launchctl bootstrap failed:")


def test_retire_unloaded_copies(domain):
    service, label, publish, folder = domain
    old = old_label(label)
    other = publish(old + ".other", "other.plist")
    publish(old, "alias.plist")
    publish(old, f"{old}.plist", broken=True)
    assert service.retire_old_label(label, folder)
    assert not service.old_job_present(label, folder)
    assert service.installed_jobs(OLD_PREFIX, folder) == [(old + ".other", other)]


def test_job_list(listing):
    service, label, available = listing
    if available:
        jobs = service.list_jobs()
        assert jobs == sorted(jobs) and label not in jobs
    else:
        with pytest.raises(LaunchdError, match="launchctl list"):
            service.list_jobs()


@pytest.mark.parametrize("pending", [False, True], ids=["accepted", "already-unloading"])
def test_slow_reinstall(delayed_job, pending):
    service, label, clock, plist = delayed_job(35, pending=pending)
    assert service.reinstall(label, plist) == ReinstallResult(True)
    assert clock.monotonic() >= 35
    assert service.job_status(label) is not None


@pytest.mark.parametrize("current", [True, False], ids=["current", "retiring"])
def test_bootout_already_pending(delayed_job, current):
    service, label, clock, _ = delayed_job(3, pending=True)
    start = clock.monotonic()
    assert service.unload(label, wait_pending=current) is current
    assert clock.monotonic() - start == pytest.approx(3 if current else 0)
    assert (service.job_status(label) is None) is current


def test_bootout_deadline(delayed_job):
    service, label, clock, _ = delayed_job(2, timeout=1)
    start = clock.monotonic()
    assert not service.unload(label)
    assert clock.monotonic() - start == pytest.approx(1)
    assert service.job_status(label) is not None
    clock.sleep(1)
    assert service.job_status(label) is None


@pytest.mark.parametrize("label", ["com.test.a-buildq", "com.test.z"])
def test_runner_command(runner_command, label):
    launch, processes = runner_command
    env = {"CODETEAM_QUEUE_DIR": "/private/queue"}
    assert launch.start_queue(label, env).returncode == 0
    process, = processes.values()
    assert process.invocation.argv == ("/bin/launchctl", "kickstart", f"gui/501/{label}")
    assert process.invocation.env == env
    assert process.invocation.cwd == "/" and process.invocation.new_session


def test_queue_kickstart(installable):
    service, label, publish, folder = installable
    env = {"CODETEAM_QUEUE_DIR": str(folder)}
    missing = service.start_queue(label, env)
    assert missing.returncode != 0 and (missing.stderr or missing.stdout)
    assert service.install(publish(label, "runner.plist")).installed
    assert service.start_queue(label, env).returncode == 0
    assert "pid =" in service.job_status(label)


@pytest.mark.parametrize("errors", [(), ("first",), ("first", "second"), ("first", "")])
def test_bootstrap_retry(retry_job, errors):
    service, path, clock = retry_job
    installed = service.install(path)
    assert installed.installed is (len(errors) < 2)
    assert installed.reason == ("launchctl bootstrap failed: " + errors[-1] if len(errors) == 2 else None)
    assert clock.monotonic() == (2 if errors else 0)
