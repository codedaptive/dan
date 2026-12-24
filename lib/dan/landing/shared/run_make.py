from pathlib import Path

from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.ports.landing import LandingPorts


def run_make(ports: LandingPorts, tree: Path, *args: str) -> Result:
    """Run make in tree with this checkout's zone makefile loaded."""
    home = ports.bin_dir.parent
    env = ports.child_env(MAKEFILES=str(home / "zone" / "zone.mk"), **{env_name("CODETEAM_HOME"): str(home)})
    return ports.proc.run(["make", "--no-print-directory", *args], cwd=str(tree), env=env, stdin=None)
