"""load_docs_queue: land's docs queue reader, bin/land_v55/docs_queue.py, loaded by path at call time."""
import importlib.util

from dan.team.constants import CT_HOME


def load_docs_queue():
    """The docs_queue module, with docs_next and docs_done; raises when the file is missing or fails to load."""
    path = CT_HOME / "bin" / "land_v55" / "docs_queue.py"
    spec = importlib.util.spec_from_file_location("land_v55_docs_queue", path)
    if spec is None or spec.loader is None:
        raise FileNotFoundError(path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
