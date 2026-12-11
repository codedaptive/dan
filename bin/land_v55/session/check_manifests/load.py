host: object  # set by bin/codeteam-check-manifests before this file runs: its globals, read at call time


def load(name, path):
    ld = host.importlib.machinery.SourceFileLoader(name, str(path))
    sp = host.importlib.util.spec_from_loader(name, ld)
    m = host.importlib.util.module_from_spec(sp)
    host.sys.modules[name] = m
    ld.exec_module(m)
    return m
