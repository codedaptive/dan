"""reinstall: boot out and reload a launchd job, for codeteam_launchd.reinstall."""

from pathlib import Path

host: object  # a live view of share/codeteam_launchd.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_launchd's behalf


def reinstall(label: str, plist, uid: int, *, run=None, sleep=None,
              poll_s: float = host.POLL_S, retry_s: float = host.RETRY_S) -> host.ReinstallResult:
    """Boot a job out, wait for it to unload, then bootstrap it again; a LABEL_PREFIX job retires its old copy first.

    A label under LABEL_PREFIX first has its OLD_LABEL_PREFIX copy booted out and every plist of that copy, beside
    `plist`, removed (retire_old_label). When the old job is still loaded after its bootout, the result is False,
    naming the old label, and the job under `label` is neither booted out nor bootstrapped, so a running one stays
    loaded. Any other label is reinstalled without the retire step.
    """
    run = run or host.subprocess.run
    sleep = sleep or host.time.sleep
    if label.startswith(f"{host.LABEL_PREFIX}.") and not host.retire_old_label(
            label, Path(plist).parent, uid, run=run, sleep=sleep):
        old = host.OLD_LABEL_PREFIX + label[len(host.LABEL_PREFIX):]
        return host.ReinstallResult(False, f"{old} is still loaded after its bootout")
    target = f"gui/{uid}/{label}"
    host._launchctl(["launchctl", "bootout", target], run)
    host.wait_for_bootout(target, run=run, sleep=sleep, poll_s=poll_s)
    error = host.bootstrap(f"gui/{uid}", plist, run=run, sleep=sleep, retry_s=retry_s)
    if error is not None:
        return host.ReinstallResult(False, f"launchctl bootstrap failed: {error}")
    return host.ReinstallResult(True)
