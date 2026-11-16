"""Turn off git's background maintenance in a test's seed repository.

A `git commit` can start a detached auto-maintenance, which writes and then removes
`.git/objects/maintenance.lock`; a `shutil.copytree` of the seed running at that moment fails with
'No such file'. Call `quiet_seed` right after the seed's `git init` and before its first commit (after
that commit the maintenance may already be running). The settings go in the repository's own
`.git/config`, which the copy carries, so every case copied from the seed is quiet too.

`--git-dir` and not `-C`: zone-tool's child environment keeps the GIT_* variables, and an inherited
GIT_DIR would point `-C` at the outer repository.

Run as a script, it checks itself on a throwaway repository.
"""
import os
import subprocess
import tempfile
from pathlib import Path


def quiet_seed(repo: Path) -> None:
    for key, value in (("maintenance.auto", "false"), ("gc.auto", "0")):
        subprocess.run(["git", f"--git-dir={repo / '.git'}", "config", key, value],
                       check=True, capture_output=True, text=True)


def _local(repo: Path, key: str) -> str:
    return subprocess.run(["git", f"--git-dir={repo / '.git'}", "config", "--local", "--get", key],
                          check=True, capture_output=True, text=True).stdout.strip()


if __name__ == "__main__":
    for name in [key for key in os.environ if key.startswith("GIT_")]:
        del os.environ[name]
    with tempfile.TemporaryDirectory() as scratch:
        seed = Path(scratch) / "repo"
        subprocess.run(["git", "init", "-q", str(seed)], check=True, capture_output=True)
        quiet_seed(seed)
        assert _local(seed, "maintenance.auto") == "false", "maintenance.auto not false"
        assert _local(seed, "gc.auto") == "0", "gc.auto not 0"
    print("quiet_seed: maintenance.auto=false and gc.auto=0 written to the repository's own config")
