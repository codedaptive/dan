import functools
import io
import json
from pathlib import Path
import runpy

import pytest


SETUP = runpy.run_path(str(Path(__file__).with_name("conftest.py")))


@pytest.fixture(scope="module")
def cleared(tmp_path_factory):
    scratch = tmp_path_factory.mktemp("clear-incremental")
    rust = scratch / "team-r"
    other = scratch / "team-other"
    queue = scratch / "queue"
    queue.mkdir()
    manifests = [scratch / "r.toml", scratch / "other.toml"]
    manifests[0].write_text(f'worktree_root = {json.dumps(str(rust))}\n[env]\nCODETEAM_CARGO_TARGET = "1"\n')
    manifests[1].write_text(f'worktree_root = {json.dumps(str(other))}\n[env]\n')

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
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x" * size)
    (queue / "running.json").write_text(json.dumps({
        "state": "running", "worktree": str(rust / "wo/buildq/order-2"),
    }))

    SETUP["load_watchdog"]()
    clear = SETUP["module"]("clear_incremental").clear_incremental
    runs_from = SETUP["module"]("runs_from").runs_from
    out = io.StringIO()
    total = clear(manifests, queue, runs_from=functools.partial(runs_from, agents=scratch / "LaunchAgents"), out=out)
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
def test_clear_incremental(cleared, kind, path, expected):
    scratch, lines, total = cleared
    if kind == "exists":
        assert (scratch / path).exists() is expected
    elif kind == "freed":
        assert f"freed {expected} {scratch / path}" in lines
    elif kind == "skipped":
        assert f"skipped {scratch / path}: a build is queued or running" in lines
    elif kind == "last":
        assert lines[-1] == expected
    else:
        assert total == expected
