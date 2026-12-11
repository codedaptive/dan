# now: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")
