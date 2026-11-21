"""codeteam v1 loaded as a library. `v1` is made here, once, at import: every module that uses v1 imports this one
object, so a patch of an attribute on it reaches every caller."""
import importlib.machinery
import importlib.util

from .constants import CT_HOME


def load_v1():
    p = CT_HOME / "bin" / "codeteam"
    loader = importlib.machinery.SourceFileLoader("codeteam_v1", str(p))
    spec = importlib.util.spec_from_loader("codeteam_v1", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


v1 = load_v1()
