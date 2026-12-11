# safe: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def safe(name):
    return re.sub(r"[^A-Za-z0-9._-]", "_", name)
