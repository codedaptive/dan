import os
import subprocess
from pathlib import Path

from codeteam_runner_down import runner_down_note

from buildq.watchdog.constants import RUNNER_JOBS


def tell_orchestrator(checkout, manifest, root, stem, problem, run=None, popen=None):
    """One NOTE to the team's orchestrator about a runner that is down (D497), through the codeteam2 of the checkout
    the team runs (mortar's is codeteam-jj's); started and not waited for. The note carries what launchd says."""
    run, popen = run or subprocess.run, popen or subprocess.Popen
    job = f"gui/{os.getuid()}/com.bob.codeteam-{RUNNER_JOBS[problem.split(' ')[0]]}.{stem}"
    try:
        printed = run(["launchctl", "print", job], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        printed = ""
    popen([str(Path(checkout) / "v2" / "bin" / "codeteam2"), "say", str(manifest), "general", "codeteam", "NOTE", "orc",
           runner_down_note(problem, printed, root, manifest)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
          stderr=subprocess.DEVNULL, start_new_session=True)
