# stop_steps: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stop_steps(procs) -> None:
    """Stop the steps still running, each its whole process group (they start in their own sessions), when the run is
    interrupted: a land stopped by SIGTERM or Ctrl-C (Orc-Moot #4053, D382). A step's queued build job is the build
    queue's and is left to it."""
    for _, _, pr in procs:
        if pr.poll() is None:
            try:
                os.killpg(pr.pid, signal.SIGTERM)
            except OSError:
                pass
