"""docs_queue_module: docs_queue.py beside this file, loaded by path."""
from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType


def docs_queue_module() -> ModuleType:
    """A fresh load of docs_queue.py, which the v2 loop also loads by path."""
    spec = importlib.util.spec_from_file_location("docs_queue", Path(__file__).resolve().parent / "docs_queue.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
