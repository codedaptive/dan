import os
import subprocess
from pathlib import Path

from codeteam_runner_down import runner_down_note
from codeteam_runner_jobs import LABEL_PREFIX, OLD_LABEL_PREFIX

from buildq.watchdog.constants import RUNNER_JOBS


def tell_orchestrator(checkout, manifest, root, stem, problem, run=None, popen=None):
    """One NOTE to the team's orchestrator about a runner that is down (D497), through the codeteam2 of the checkout
    the team runs (mortar's is codeteam-jj's); started and not waited for. The note carries what launchd prints for the
    runner's LABEL_PREFIX job, or for its OLD_LABEL_PREFIX job when that print fails."""
    run, popen = run or subprocess.run, popen or subprocess.Popen
    name = f"codeteam-{RUNNER_JOBS[problem.split(' ')[0]]}.{stem}"
    # An installed job keeps its old label until it is reinstalled (land's installers are another lane's), so both
    # prefixes exist side by side for a time.
    printed = _print(run, f"gui/{os.getuid()}/{LABEL_PREFIX}.{name}")
    if printed is None:
        printed = _print(run, f"gui/{os.getuid()}/{OLD_LABEL_PREFIX}.{name}") or ""
    popen([str(Path(os.path.expanduser(checkout)) / "v2" / "bin" / "codeteam2"), "say", str(manifest), "general", "codeteam", "NOTE", "orc",
           runner_down_note(problem, printed, root, manifest)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
          stderr=subprocess.DEVNULL, start_new_session=True)


def _print(run, job):
    """What `launchctl print` says of the job, or None when the print fails."""
    try:
        r = run(["launchctl", "print", job], capture_output=True, text=True)
    except OSError:
        return None
    return None if r.returncode else r.stdout
