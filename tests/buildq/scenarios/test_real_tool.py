# codechi:test zut
from pathlib import Path

import pytest

from dan.buildq.slot.real_tool import real_tool
from dan.model.errors import ToolNotFound


@pytest.mark.parametrize("name, env, binaries, links, expected", [
    pytest.param(
        "cargo", {"PATH": "/scratch/bob/.cargo/bin"},
        (("/scratch/claude/.cargo/bin/cargo", "cargo"),),
        (("/scratch/bob", "/scratch/claude"),),
        "/scratch/bob/.cargo/bin/cargo", id="symlinked-path-dir",
    ),
    pytest.param(
        "cargo", {"PATH": "/opt/rust/bin"},
        (("/opt/rust/bin/rustup", "rustup binary"),),
        (("/opt/rust/bin/cargo", "rustup"),),
        "/opt/rust/bin/cargo", id="rustup-proxy",
    ),
    pytest.param(
        "cargo", {"PATH": "/wrap/bin:/usr/bin:/bin", "CARGO_HOME": "/scratch/bob/.cargo"},
        (("/wrap/bin/cargo", 'exec codeteam-slot cargo "$@"'),
         ("/scratch/claude/.cargo/bin/rustup", "rustup binary")),
        (("/scratch/bob", "/scratch/claude"),
         ("/scratch/claude/.cargo/bin/cargo", "rustup")),
        "/scratch/bob/.cargo/bin/cargo", id="cargo-home-through-symlinked-home",
    ),
    pytest.param(
        "cargo", {"PATH": "/wrap/bin", "CARGO_HOME": "/ch"},
        (("/wrap/bin/cargo", 'exec codeteam-slot cargo "$@"'),
         ("/ch/bin/cargo", 'exec codeteam-slot cargo "$@"')),
        (), ToolNotFound, id="cargo-home-wrapper-skipped",
    ),
    pytest.param(
        "ccjin", {"PATH": "/usr/bin", "CARGO_HOME": "/ch"},
        (("/ch/bin/ccjin", "ccjin binary"),),
        (), ToolNotFound, id="ccjin-not-from-cargo-home",
    ),
    pytest.param(
        "ccjin", {"PATH": "/usr/bin"},
        (("/scratch/home/.cargo/bin/ccjin", "ccjin binary"),),
        (), ToolNotFound, id="ccjin-not-from-home-cargo",
    ),
    pytest.param(
        "swift", {"PATH": "/usr/bin"},
        (("/scratch/home/.cargo/bin/swift", "swift binary"),),
        (), ToolNotFound, id="swift-not-from-home-cargo",
    ),
    pytest.param(
        "cargo", {"PATH": "/usr/bin"},
        (("/scratch/home/.cargo/bin/cargo", "cargo binary"),),
        (), "/scratch/home/.cargo/bin/cargo", id="cargo-from-home-cargo",
    ),
])
def test_real_tool(ports, name, env, binaries, links, expected):
    ports.home = Path("/scratch/home")
    for binary, body in binaries:
        ports.files.ensure_folder(Path(binary).parent)
        ports.files.write_text(binary, body, mode=0o755)
    for link, target in links:
        ports.files.ensure_folder(Path(link).parent)
        ports.files.symlink(link, target)
    if expected is ToolNotFound:
        with pytest.raises(ToolNotFound):
            real_tool(ports, name, env)
    else:
        assert real_tool(ports, name, env) == expected
