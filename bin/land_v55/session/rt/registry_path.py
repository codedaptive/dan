host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def registry_path(args):
    p = getattr(args, "registry", None) or host.os.environ.get("CODETEAM_REGISTRY")
    if not p:
        host.sys.exit("set --registry or CODETEAM_REGISTRY")
    return host.Path(p)
