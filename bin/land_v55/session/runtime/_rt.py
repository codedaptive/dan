from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _rt():
    # load_module() is gone in Python 3.15 (Homebrew moved python3 to it 2026-10-21
    # 17:43); from then every _rt() call failed, procreg included, so no pid was recorded.
    if host._RT is None:
        import importlib.util
        from importlib.machinery import SourceFileLoader
        path = str(host.TOOL_DIR / "bin" / "codeteam-rt")
        spec = importlib.util.spec_from_loader("codeteam_rt", SourceFileLoader("codeteam_rt", path))
        host._RT = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(host._RT)
    return host._RT
