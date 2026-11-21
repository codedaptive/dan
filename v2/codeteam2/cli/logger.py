import datetime as dt


LOG_MAX = 10 * 1024 * 1024       # codeteam2.log is moved to codeteam2.log.1 at this size


def logger(team):
    path = team.dir / "codeteam2.log"

    def log(msg):
        line = f"{dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')} {msg}"
        print(line, flush=True)
        try:
            if path.exists() and path.stat().st_size > LOG_MAX:
                path.replace(path.with_name(path.name + ".1"))
        except OSError:
            pass
        with path.open("a") as f:
            f.write(line + "\n")
    return log
