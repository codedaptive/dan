from __future__ import annotations

# File extensions a validation test's name can end in: a name ending in one is a file, never a dotted Python module
# name, so check.test.ts is not read as check/test/ts.py.
_FILE_EXTENSIONS = frozenset({"py", "pyi", "ts", "tsx", "js", "jsx", "mjs", "cjs", "swift", "rs", "sh", "bash", "zsh",
                              "go", "rb", "java", "kt", "kts", "c", "h", "cc", "cpp", "hpp", "m", "mm", "cs", "php",
                              "json", "toml", "yaml", "yml", "md", "txt"})


def is_module_name(name: str) -> bool:
    """Whether a validation test's name is a dotted Python module name (pkg.mod.test_x, read as pkg/mod/test_x.py):
    every dot-separated part is a Python identifier and the last part is not a file extension (Orc ruling #6998). A
    path (any "/") or a file name such as check.test.ts is not."""
    parts = name.split(".")
    return all(part.isidentifier() for part in parts) and parts[-1] not in _FILE_EXTENSIONS
