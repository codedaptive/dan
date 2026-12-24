from pathlib import Path

import pytest


def serve_log_proof(estate: Path, port: int, lines: list[str]) -> None:
    if not any("IN-MEMORY backend (--in-memory)" in line and "identity in memory" in line for line in lines):
        pytest.fail("Scratch moot did not report an in-memory backend with identity in memory")
    start = f"mootx01 serve starting (estate: dan-contract [registered] at {estate},"
    if not any(start in line for line in lines):
        pytest.fail(f"Scratch moot did not report a registered dan-contract estate at {estate}")
    if port == 4242:
        pytest.fail("Scratch moot selected live port 4242")
    if not any("mootx01 serve ready" in line and f"127.0.0.1:{port})" in line for line in lines):
        pytest.fail(f"Scratch moot did not report ready on 127.0.0.1:{port}")
