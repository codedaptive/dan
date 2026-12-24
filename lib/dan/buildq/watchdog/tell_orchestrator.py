from dan.buildq.watchdog.constants import RUNNER_JOBS
from dan.buildq.watchdog.runner_problems import runner_status
from dan.paths.new_stored_names import NEW_STORED


def tell_orchestrator(ports, checkout, manifest, root, stem, problem):
    name = f"codeteam-{RUNNER_JOBS[problem.split(' ')[0]]}.{stem}"
    printed = runner_status(ports.launchd, name, tolerate_errors=True) or ""
    note = ports.rules.runner_down_note(problem, printed, root, manifest)
    ports.proc.spawn_detached([str(ports.expand(checkout) / "v2" / "bin" / "codeteam2"),
                               "say", str(manifest), "general", NEW_STORED.sender, "NOTE", "orc", note])
