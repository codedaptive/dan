# out: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def out(cwd, *args):
    return git(cwd, *args).stdout.strip()
