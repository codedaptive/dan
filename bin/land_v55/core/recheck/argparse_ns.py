# argparse_ns: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def argparse_ns(**kw):
    import types
    return types.SimpleNamespace(**kw)
