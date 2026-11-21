# def_test_folder: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Named def_test_folder, not test_folder: zone-tool runs pytest over any folder holding a test_*.py
# file, and would collect this file as tests.

def test_folder(tree: str | Path, folder: str, path_lane: bool) -> bool:
    if folder.strip("/") in ("", "."):
        return False                    # a whole-repo lane has no test folder of its own
    p = Path(tree) / folder
    if not p.is_dir():
        return False
    return path_lane or any((p / m).exists() for m in ("Package.swift", "Cargo.toml", "pyproject.toml", "tests", "Tests")) \
        or any(f"/{t}/" in f"/{folder}/" for t in ("tests", "Tests", "__tests__"))
