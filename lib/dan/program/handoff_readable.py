from collections.abc import Mapping
from pathlib import Path

from dan.ports.files import Files
from dan.program.verb_access import verb_access


def handoff_readable(
    manifest: Mapping, seat: str, *, environ: Mapping[str, str],
    machine_toml: Path, manifest_path: Path, files: Files | None = None,
) -> str | None:
    return verb_access(manifest, {**environ, "CODETEAM_SESSION": seat}, "repo", "handoff", "read",
                       machine_toml=machine_toml, manifest_path=manifest_path, files=files)
