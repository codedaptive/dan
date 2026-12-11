"""run: one command for the restart test, without the caller's CODETEAM_SESSION unless env is given."""
import os
import subprocess


def run(*a, env=None, check=False, timeout=180):
    r = subprocess.run([str(x) for x in a], capture_output=True, text=True, timeout=timeout,
                       env=env if env is not None else {k: v for k, v in os.environ.items() if k != "CODETEAM_SESSION"})
    if check and r.returncode:
        raise SystemExit(f"failed: {' '.join(map(str, a))}\n{r.stdout}{r.stderr}")
    return r
