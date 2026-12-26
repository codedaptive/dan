# codechi:test zit
"""Checker arguments and clean-HEAD caching inside a request worktree."""
from dataclasses import replace
from pathlib import Path

import pytest
from dan.model.process import Result
from dan.testing.zone import Checkout, fake_tree
from dan.zone.cmd_check import cmd_check


@pytest.fixture
def check_repo(zone_ports, tmp_path):
    p = zone_ports
    p.cwd = tmp_path / "base"
    p.git.init(str(p.cwd))
    checkout = Checkout(p, {"pkg/a.py": "value = 1\n"})
    folder = tmp_path / "wo/pkg/r1"
    p.git.add_worktree(checkout.repo, str(folder), "HEAD", detached=True)
    git_dir = Path(p.git.git_dir(str(folder)))
    fake_tree(p.files, git_dir, {"wuji-folder.json": '{"kind": "request", "zone": "pkg"}'})
    fake_tree(p.files, folder, {".git": f"gitdir: {git_dir}\n", "pkg/a.py": checkout.read("pkg/a.py")})
    p.env = {"ZONE_CHECK_CMD": "check-args"}
    log = []

    def record(call):
        assert call.argv[:4] == ("sh", "-c", 'check-args "$@"', "zone-check")
        log.append("".join(f"<{arg}>" for arg in call.argv[4:]) or "<>")
        return 0, Result(0)

    p.proc.programs["sh"] = record
    return checkout, folder, log


@pytest.mark.parametrize("location,d,expected,suffix", [
    pytest.param("folder", "pkg", "<pkg><--wo><r1>", " pkg --wo r1", id="request"),
    pytest.param("repo", "pkg", "<pkg>", " pkg", id="plain-repo"),
    pytest.param("folder", ".", "<>", "", id="request-no-paths"),
])
def test_check_arguments(check_repo, location, d, expected, suffix):
    checkout, folder, log = check_repo
    if location == "folder":
        checkout.ports = replace(checkout.ports, cwd=folder)
    result = checkout.run(cmd_check, d)
    assert result.returncode == 0, result.stdout + result.stderr
    assert log == [expected]
    assert result.stdout.splitlines()[-1] == f"zone-check: clean (check-args{suffix})"


def test_check_after_save(check_repo):
    checkout, folder, log = check_repo
    p = checkout.ports = replace(checkout.ports, cwd=folder)
    p.files.write_atomic(folder / "pkg/a.py", "value = 2\n")
    p.git.working(str(folder)).files["pkg/a.py"] = b"value = 2\n"
    for step, expected_count in [("dirty", 1), ("saved", 2), ("unchanged", 2)]:
        if step == "saved":
            p.git.stage(str(folder))
            p.git.commit(str(folder), "edit a")
        result = checkout.run(cmd_check, "pkg")
        assert result.returncode == 0, result.stdout + result.stderr
        assert len(log) == expected_count
