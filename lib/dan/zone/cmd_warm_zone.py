"""Start a detached warm build in a zone worktree."""
from pathlib import Path

from dan.paths.env_name import env_name
from dan.zone.configured_manifest import configured_manifest
from dan.zone.ports import Ports
from dan.zone.usage_error import usage_error


def cmd_warm_zone(args: list[str], *, ports: Ports) -> int:
    match args:
        case [folder] if folder != "--zone":
            zone = ports.env.get(env_name("CODETEAM_ZONE"))
            if not zone:
                print(f"warm-zone: nothing to build in {folder}")
                return 0
        case [folder, "--zone", zone]:
            pass
        case _:
            usage_error("usage: zone-tool warm-zone <zone folder> [--zone <ZONE>]")

    package = Path(folder) / zone
    if not (ports.files.exists(package / "rust" / "Cargo.toml") or ports.files.exists(package / "Package.swift")):
        print(f"warm-zone: nothing to build in {package}")
        return 0

    git_dir = Path(ports.git.git_dir(folder))
    token = ports.files.lock(git_dir / "codeteam-warm-zone.lock", timeout=0)
    if token is None:
        print(f"warm-zone: a warm is already running in {folder}")
        return 0
    try:
        env = dict(ports.env)
        manifest = configured_manifest(ports.env, ports=ports)
        if manifest is not None:
            for key, value in manifest.get("env", {}).items():
                env[key] = ports.expand(str(value))
        env.update({
            "CARGO_TARGET_DIR": str(Path(folder) / "cargo-target"),
            env_name("CODETEAM_CARGO_TARGET"): "1",
            "MOOT_SWIFT_XCODE": "1",
            env_name("CODETEAM_ZONE"): zone,
            env_name("CODETEAM_WARMING"): "1",
            env_name("CODETEAM_SLOT_CLASS"): "dev",
            "MAKEFILES": str(ports.root / "zone" / "zone.mk"),
            env_name("CODETEAM_HOME"): str(ports.root),
        })
        ports.proc.spawn_detached(
            ["nice", "-n", "10", "make", "--no-print-directory", "warm-build"],
            cwd=folder,
            env=env,
            log=str(git_dir / "warm-zone.log"),
            pass_fds=(ports.files.lock_descriptor(token),),
        )
    finally:
        ports.files.unlock(token)
    print(f"warm-zone: started warm build for {package}")
    return 0
