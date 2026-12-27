from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from dan.manifest.check_codex_launch import check_codex_launch
from dan.manifest.codex_launch_refused import CodexLaunchRefused
from dan.manifest.codex_policy import CodexPolicy
from dan.manifest.codex_profile_stem import codex_profile_stem
from dan.manifest.toml_text import toml_text
from dan.model.harness.selection import Selection
from dan.paths.codex_home import codex_home
from dan.ports.files import Files
from dan.runtime.codex_launch_argv import codex_launch_argv


def codex_profile_write(files: Files, team: str, seat: str, developer_instructions: str, *,
                        environ: Mapping[str, str], codex: str, folder: str, selection: Selection,
                        policy: CodexPolicy | None, hooks_file: bytes, trusted_hooks_sha256: str | None,
                        team_root: str) -> Path:
    data = toml_text({"developer_instructions": developer_instructions,
                      "plugins": {f"ccdan@dan-{team}": {"enabled": True}}}).encode()
    stem = codex_profile_stem(team, seat, data)
    if not environ.get("CODEX_HOME", "").strip():
        raise CodexLaunchRefused("codex-home-unset", "CODEX_HOME")
    home = codex_home(environ, files.expanduser)
    check_codex_launch(team, seat, data, files.read_bytes(home / "config.toml"),
                       codex_launch_argv(codex, folder, stem, selection), policy=policy, environ=environ,
                       hooks_file=hooks_file, trusted_hooks_sha256=trusted_hooks_sha256, team_root=team_root)
    path = home / f"{stem}.config.toml"
    files.write_atomic(path, data, mode=0o444)
    return path
