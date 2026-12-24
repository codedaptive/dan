from pathlib import Path

import pytest


def open_paths_proof(
    opens: list[tuple[str, str, str]], roots: tuple[Path, ...], read_only: tuple[Path, ...],
) -> None:
    if not opens:
        pytest.fail("lsof returned no file paths for scratch moot")
    roots = tuple(root.resolve() for root in roots)
    failures = []
    for fd, access, name in opens:
        path = Path(name).resolve()
        if any(path.is_relative_to(root) for root in roots):
            continue
        if (fd == "txt" or access == "r") and any(path.is_relative_to(item) for item in read_only):
            continue
        failures.append(f"{name} (fd {fd}, access {access or '-'})")
    if failures:
        pytest.fail("Disallowed scratch moot opens:\n" + "\n".join(failures))
