# codechi:test zut
"""The checkout's disposable Ting index is removed only after its writer stops."""
import json

import pytest

from dan.model.process import Result
from dan.testing.zone import Checkout, fake_tree
from dan.zone.cmd_tingclean import cmd_tingclean


@pytest.mark.parametrize("case", [
    "absent-index",
    "dead-writer",
    "live-writer",
    "foreign-writer",
    "second-run",
    "remove-fails",
    "git-root",
])
def test_cmd_tingclean(zone_ports, tmp_path, case):
    p = zone_ports
    root = tmp_path
    index = root / ".ccting"
    p.env["CODETEAM_CCTING"] = "ting-stub"
    calls = []

    def ting(call):
        calls.append(call.argv)
        return 0, Result(1, stderr=b"remove failed deliberately") if case == "remove-fails" else Result(0)

    p.proc.programs["ting-stub"] = ting
    pid = 70888
    if case in ("live-writer", "foreign-writer"):
        p.proc.programs["writer"] = lambda call: (1000, Result(0))
        pid = p.proc.spawn_detached(["writer"])

    if case != "absent-index":
        writer_root = root / "other" if case == "foreign-writer" else root
        writer = json.dumps({"pid": pid, "mode": "builder", "root": str(writer_root), "stateDir": "state"})
        assert len(writer) <= 512
        fake_tree(p.files, index, {
            "ccting.db": "1234", "ccting.db-wal": "123", "ccting.db-shm": "12",
            "ccting-search-main/part": "12345", "ccting-search-extra": "1234",
            "writer.pid": writer.ljust(512), ".gitignore": "*", "config": "keep",
        })

    if case == "git-root":
        p.root = root / "elsewhere"
        p.cwd = root / "subfolder"
        fake_tree(p.files, p.root / ".ccting", {"ccting.db": "neighbour"})

    checkout = Checkout(p, {"initial.txt": "x"})
    result = checkout.run(cmd_tingclean)
    expected_calls = [] if case in ("absent-index", "foreign-writer") else [
        ("ting-stub", "project", "remove", str(root))
    ]
    assert calls == expected_calls
    if case in ("live-writer", "remove-fails"):
        assert result.returncode != 0
        if case == "live-writer":
            assert str(pid) in result.stderr and "still running" in result.stderr
            assert p.proc.pid_alive(pid)
        else:
            assert "remove failed deliberately" in result.stderr
    else:
        assert result.returncode == 0
        expected_bytes = 0 if case in ("absent-index", "foreign-writer") else 530
        assert result.stdout.strip() == f"tingclean: {expected_bytes} bytes reclaimed from {index}"

    if case != "absent-index":
        assert p.files.read_text(index / ".gitignore") == "*"
        assert p.files.read_text(index / "config") == "keep"
        kept = case in ("live-writer", "foreign-writer", "remove-fails")
        for name in ("ccting.db", "ccting.db-wal", "ccting.db-shm", "ccting-search-main/part",
                     "ccting-search-extra", "writer.pid"):
            assert p.files.exists(index / name) is kept

    if case == "foreign-writer":
        assert p.proc.pid_alive(pid)
    if case == "git-root":
        assert p.files.read_text(p.root / ".ccting/ccting.db") == "neighbour"
    if case == "second-run":
        result = checkout.run(cmd_tingclean)
        assert result.returncode == 0
        assert result.stdout.strip() == f"tingclean: 0 bytes reclaimed from {index}"
        assert calls == expected_calls
