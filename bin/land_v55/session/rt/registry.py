host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


@host.contextmanager
def registry(args):
    path = host.registry_path(args)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(path) + ".lock", "w") as lock:
        host.fcntl.flock(lock, host.fcntl.LOCK_EX)
        data = host.json.loads(path.read_text()) if path.exists() else {"sessions": {}}
        yield data
        tmp = path.with_suffix(".tmp")
        tmp.write_text(host.json.dumps(data, indent=1, sort_keys=True) + "\n")
        host.os.replace(tmp, path)
