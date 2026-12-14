from dan.model.process import Result
from dan.team.constants import CODETEAM2


def ct2(ports, *args, capture: bool = False) -> Result:
    cmd = [ports.python, str(CODETEAM2), *map(str, args)]
    return ports.proc.run(cmd, capture="both" if capture else "inherit", stdin=None)
