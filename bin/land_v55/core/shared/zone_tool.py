# zone_tool: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def zone_tool():
    loader = importlib.machinery.SourceFileLoader("zone_tool", str(HERE / "zone-tool"))
    spec = importlib.util.spec_from_loader("zone_tool", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod
