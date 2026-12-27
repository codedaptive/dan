import plistlib

from dan.buildq.install_job import install_job
from dan.buildq.watchdog.constants import LABEL
from dan.model.launchd_job import launchd_job


def install(ports) -> str:
    log = str(ports.root / "run" / "watchdog.log")
    program = ports.root / "bin" / "codeteam-watchdog"
    return install_job(ports, LABEL, program, plistlib.dumps(launchd_job(
        LABEL, [str(program)], ports.home,
        keys={"StartInterval": 300, "RunAtLoad": True, "StandardOutPath": log, "StandardErrorPath": log},
    )))
