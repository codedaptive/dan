# codechi:test zit
import functools
import io
import json

import pytest
from dan.buildq.watchdog.clear_incremental import clear_incremental
from dan.buildq.watchdog.runs_from import runs_from
from dan.paths.env_name import env_name


@pytest.fixture
def cleared(ports, tmp_path):
    scratch = tmp_path
    rust = scratch / "team-r"
    other = scratch / "team-other"
    queue = scratch / "queue"
    ports.files.ensure_folder(queue)
    manifests = [scratch / "r.toml", scratch / "other.toml"]
    ports.files.write_atomic(manifests[0], f'worktree_root = {json.dumps(str(rust))}\n[env]\n{env_name("CODETEAM_CARGO_TARGET")} = "1"\n')
    ports.files.write_atomic(manifests[1], f'worktree_root = {json.dumps(str(other))}\n[env]\n')

    files = {
        "team-r/jj-integration/cargo-target/debug/incremental/a": 100,
        "team-r/jj-integration/cargo-target/aarch64-apple-darwin/release/incremental/b": 50,
        "team-r/jj-integration/cargo-target/debug/deps/c": 1,
        "team-r/jj-integration/target/debug/incremental/d": 1,
        "team-r/wo/buildq/order-1/cargo-target/debug/incremental/e": 30,
        "team-r/wo/buildq/order-2/cargo-target/debug/incremental/f": 1,
        "team-r/zwt/buildq/cargo-target/debug/incremental/g": 1,
        "team-other/jj-integration/cargo-target/debug/incremental/h": 1,
    }
    for name, size in files.items():
        path = scratch / name
        ports.files.ensure_folder(path.parent)
        ports.files.write_atomic(path, b"x" * size)
    ports.files.write_atomic(queue / "running.json", json.dumps({
        "state": "running", "worktree": str(rust / "wo/buildq/order-2"),
    }))

    out = io.StringIO()
    total = clear_incremental(ports, manifests, queue, runs_from=functools.partial(runs_from, ports, agents=scratch / "LaunchAgents"), out=out)
    return scratch, out.getvalue().splitlines(), total


@pytest.mark.parametrize("kind, path, expected", [
    ("exists", "team-r/jj-integration/cargo-target/debug/incremental", False),
    ("exists", "team-r/jj-integration/cargo-target/aarch64-apple-darwin/release/incremental", False),
    ("exists", "team-r/jj-integration/cargo-target/debug/deps/c", True),
    ("exists", "team-r/jj-integration/target/debug/incremental/d", True),
    ("exists", "team-r/wo/buildq/order-1/cargo-target/debug/incremental", False),
    ("exists", "team-r/wo/buildq/order-2/cargo-target/debug/incremental/f", True),
    ("exists", "team-r/zwt/buildq/cargo-target/debug/incremental/g", True),
    ("exists", "team-other/jj-integration/cargo-target/debug/incremental/h", True),
    ("freed", "team-r/jj-integration/cargo-target/debug/incremental", 100),
    ("freed", "team-r/jj-integration/cargo-target/aarch64-apple-darwin/release/incremental", 50),
    ("freed", "team-r/wo/buildq/order-1/cargo-target/debug/incremental", 30),
    ("skipped", "team-r/wo/buildq/order-2", None),
    ("last", "", "freed 180 bytes in total"),
    ("total", "", 180),
], ids=[
    "integration-debug-removed", "integration-triple-removed", "deps-stay", "target-stays",
    "request-removed", "busy-request-stays", "zone-stays", "non-rust-stays",
    "integration-debug-bytes", "integration-triple-bytes", "request-bytes", "busy-reported",
    "total-reported-last", "total-returned",
])
def test_clear_incremental(ports, cleared, kind, path, expected):
    scratch, lines, total = cleared
    if kind == "exists":
        assert ports.files.exists(scratch / path) is expected
    elif kind == "freed":
        assert f"freed {expected} {scratch / path}" in lines
    elif kind == "skipped":
        assert f"skipped {scratch / path}: a build is queued or running" in lines
    elif kind == "last":
        assert lines[-1] == expected
    else:
        assert total == expected
