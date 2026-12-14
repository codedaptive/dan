from dan.timefmt.stamp import Stamp, stamp

LOG_MAX = 10 * 1024 * 1024       # codeteam2.log is moved to codeteam2.log.1 at this size


def logger(ports, team):
    path = team.dir / "codeteam2.log"

    def log(msg):
        line = f"{stamp(ports.clock.now(), Stamp.LOG)} {msg}"
        ports.out(line, flush=True)
        try:
            if ports.files.exists(path) and ports.files.info(path).size > LOG_MAX:
                ports.files.move_atomic(path, path.with_name(path.name + ".1"))
        except OSError:
            pass
        ports.files.append(path, line + "\n")
    return log
