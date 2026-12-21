# codechi:test zut
from pathlib import Path

import pytest

from dan.buildq.slot.ccjin_binary import ccjin_binary


@pytest.mark.parametrize("env, binaries, use_default, expected", [
    pytest.param(
        {"PATH": "/slot/bin:/job/bin"},
        (("/slot/bin/ccjin", "codeteam-slot"), ("/job/bin/ccjin", "real")),
        False, "/job/bin/ccjin", id="skip-wrapper",
    ),
    pytest.param(
        {"PATH": "/empty"}, (("/home/builder/.cargo/bin/ccjin", "real"),),
        True, None, id="no-cargo-fallback",
    ),
    pytest.param({"PATH": "/empty"}, (), False, None, id="not-found"),
    pytest.param(
        {"ZONE_CCJIN": "/explicit/ccjin", "PATH": "/job/bin"},
        (("/explicit/ccjin", "real"), ("/job/bin/ccjin", "real")),
        False, "/explicit/ccjin", id="explicit-wins",
    ),
])
def test_ccjin_binary(ports, env, binaries, use_default, expected):
    ports.home = Path("/home/builder")
    ports.env.update(env if use_default else {"PATH": "/unused"})
    for binary, body in binaries:
        ports.files.ensure_folder(Path(binary).parent)
        ports.files.write_text(binary, body, mode=0o755)

    assert ccjin_binary(ports, None if use_default else env) == expected
