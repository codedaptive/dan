import hashlib
from pathlib import Path

from dan.landing.shared.commands import LAND_TOOL_ENV
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts


def patch_hash(ports: LandingPorts, top: Path, head: str, *not_refs: str) -> str:
    patches = _git_bytes(
        ports, top, "log", "--no-merges", "--format=commit %H", "-p", "--no-color", "--no-ext-diff",
        head, "--not", *not_refs,
    )
    ids = _git_bytes(ports, top, "patch-id", "--stable", stdin=patches)
    return hashlib.sha256(b"\n".join(sorted(line.split()[0] for line in ids.splitlines()))).hexdigest()


def _git_bytes(ports: LandingPorts, top: Path, *args: str, stdin: bytes = b"") -> bytes:
    try:
        result = ports.proc.run(
            ["git", *args], cwd=str(top), env={**ports.environment(), LAND_TOOL_ENV: "1"}, stdin=stdin,
        )
    except (OSError, ProcessError) as error:
        raise RuntimeError(f"git {args[0]}: {error}") from error
    if result.returncode:
        raise RuntimeError(f"git {args[0]} exited {result.returncode} in {top}: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout
