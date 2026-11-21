"""sh: run one command for the smoke run, stopping it on a failure."""
import subprocess

from .constants import ENV


def sh(*args, cwd=None, check=True):
    r = subprocess.run(args, cwd=cwd, env=ENV, capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"FAILED: {' '.join(map(str, args))}\n{r.stdout}\n{r.stderr}")
    return r.stdout
