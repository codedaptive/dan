from pathlib import PurePosixPath


def cargo_target_filter(p: str) -> tuple[str, str] | None:
    parts = PurePosixPath(p).parts
    if not p.endswith(".rs") or "tests" not in parts:
        return None
    if "src" in parts[:parts.index("tests")]:
        return None
    start = parts.index("tests") + 2
    modules = parts[start:]
    if not modules:
        return None
    if modules == ("main.rs",) or modules[-1] == "mod.rs":
        modules = modules[:-1]
    return PurePosixPath(*parts[:start]).as_posix(), "".join(part.removesuffix(".rs") + "::" for part in modules)
