from pathlib import Path

import pytest
from dan.model.process import Result
from dan.testing.zone import Checkout, fake_tree


@pytest.fixture
def check_repo(zone_ports, tmp_path):
    p = zone_ports
    p.cwd = tmp_path / "base"
    p.git.init(str(p.cwd))
    checkout = Checkout(p, {"pkg/test_a.py": "a = 1\n", "pkg/test_b.py": "b = 1\n"})
    p.git.create_branch(checkout.repo, "zone/pkg", "HEAD")
    folder = tmp_path / "wo/pkg/r1"
    p.git.add_worktree(checkout.repo, str(folder), "HEAD", detached=True)
    git_dir = Path(p.git.git_dir(str(folder)))
    fake_tree(p.files, git_dir, {"wuji-folder.json": '{"kind": "request", "zone": "pkg"}'})
    fake_tree(p.files, folder, {".git": f"gitdir: {git_dir}\n",
                               "pkg/test_a.py": "a = 2\n",
                               "pkg/test_b.py": checkout.read("pkg/test_b.py")})
    p.git.working(str(folder)).files["pkg/test_a.py"] = b"a = 2\n"
    p.git.stage(str(folder))
    p.git.commit(str(folder), "edit a")
    p.env = {"ZONE_CHECK_CMD": "check-args", "ZONE_CHECK_GROUP_BLIND": "1"}
    log, status = [], [0]

    def record(call):
        assert call.argv[:4] == ("sh", "-c", 'check-args "$@"', "zone-check")
        log.append("".join(f"<{arg}>" for arg in call.argv[4:]) or "<>")
        return 0, Result(status[0])

    p.proc.programs["sh"] = record
    p.proc.programs["cctao"] = lambda call: (0, Result(0, stdout=b"cctao 1.0.0\n"))
    return checkout, folder, log, status


@pytest.fixture
def compound_check_repo(check_repo):
    checkout, folder, _, _ = check_repo
    p = checkout.ports
    p.env["ZONE_CHECK_CMD"] = 'py-syntax-check "$@" && tool-check "$@"'
    p.files.write_atomic(folder / "pkg/test_b.py", "def broken(:\n")
    p.git.working(str(folder)).files["pkg/test_b.py"] = b"def broken(:\n"
    p.git.stage(str(folder))
    p.git.commit(str(folder), "break b")
    calls = []

    def check(call):
        calls.append(list(call.argv[4:]))
        for path in call.argv[4:call.argv.index("--wo")]:
            if path.endswith(".py"):
                try:
                    compile(p.files.read_text(folder / path), path, "exec")
                except SyntaxError:
                    return 0, Result(1)
        return 0, Result(0)

    p.proc.programs["sh"] = check
    return checkout, folder, calls


@pytest.fixture
def live_zone_pid(zone_ports):
    from dan.fakes.proc import Invocation, Process

    p = zone_ports
    call = Invocation(("zone-tool",), str(p.cwd), {}, b"", False)
    p.proc.processes[42] = Process(call, p.clock.now_ns() // 1000, 1, 1, p.clock.monotonic() + 10000)
    return p
