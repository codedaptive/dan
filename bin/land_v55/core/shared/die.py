# die: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def die(msg, code=REFUSED):
    print(msg, file=sys.stderr)
    sys.exit(code)
