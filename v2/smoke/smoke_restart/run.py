import os
import subprocess

from dan.paths.env_name import env_name

_SESSION = env_name("CODETEAM_SESSION")


def run(*a, env=None, check=False, timeout=180):
    r = subprocess.run([str(x) for x in a], capture_output=True, text=True, timeout=timeout,
                       env=env if env is not None else {k: v for k, v in os.environ.items() if k != _SESSION})
    if check and r.returncode:
        raise SystemExit(f"failed: {' '.join(map(str, a))}\n{r.stdout}{r.stderr}")
    return r
