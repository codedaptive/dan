import sys
from pathlib import Path

from dan.paths.env_name import env_name
from dan.zone.refused_text import refused_text
from dan.zone.storage import is_file, matches


def cargo_landing_runs(root: Path, target: str, group: str, *, ports) -> list[tuple[str, str]] | None:
    """The cargo runs of a crate folder's integration targets at landing, or None once a refusal is printed."""
    if (group == "unit" or ports.env.get(env_name("CODETEAM_LANDING")) != "1"
            or not ports.files.exists(root / target / "Cargo.toml")):
        return []
    base = ports.files.resolve(root)
    crate = ports.files.resolve(root / target)
    if not crate.is_relative_to(base):
        print(refused_text(f"{target} resolves to {crate}, outside the worktree {base}, "
                           "so test-one runs no test for it."), file=sys.stderr)
        return None
    return sorted(("cargo", test.relative_to(base).as_posix())
                  for pattern in ("*.rs", "*/main.rs")
                  for test in matches(crate / "tests", pattern, ports=ports) if is_file(test, ports=ports))
