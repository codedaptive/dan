import plistlib

from dan.buildq.install_job import install_job
from dan.model.jobs import PREFIX as LABEL_PREFIX
from dan.model.launchd_job import launchd_job


def install(ports) -> str:
    label = f"{LABEL_PREFIX}.codeteam-buildq"
    home = ports.home
    log = str(ports.root / "run" / "buildq.log")
    program = ports.root / "bin" / "codeteam-buildq"
    return install_job(ports, label, program, plistlib.dumps(launchd_job(
        label, [ports.python, str(program), "--standby"], home, path_lead=[f"{home}/.cargo/bin"],
        env={"HOME": str(home)},
        keys={"RunAtLoad": True, "KeepAlive": True, "StandardOutPath": log, "StandardErrorPath": log},
    )))
