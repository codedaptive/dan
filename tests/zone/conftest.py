"""Shared zone checkouts, group inputs and fake dependencies."""
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from functools import partial
from io import StringIO
from pathlib import Path
import os
import subprocess
import sys

import pytest
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.zone.cmd_test_run import cmd_test
from dan.zone.run_here import fallback_child
from dan.testing.zone import fake_ports, fake_tree, sample_checkout
from .package_tree import package_tree  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]


def _zone_child(ports, call):
    child = replace(ports, env=dict(call.env))
    out, err = StringIO(), StringIO()
    if call.argv[1:2] == (ports.fallback,):
        q, ticket = Path(call.argv[2]), call.argv[3]
        with redirect_stdout(out), redirect_stderr(out):
            rc = fallback_child(str(q), ticket, list(call.argv[4:]), ports=child)
        ports.files.append(q / f"{ticket}.log", out.getvalue(), mode=0o600)
        return 0, Result(rc)
    if call.argv[1:3] != (str(ports.root / "bin/zone-tool"), "test"):
        return 0, Result(2, stderr=f"python: no stand-in for {call.argv[1:]}\n".encode())
    with redirect_stdout(out), redirect_stderr(err):
        rc = cmd_test(list(call.argv[3:]), ports=child)
    return 0, Result(rc, out.getvalue().encode(), err.getvalue().encode())


@pytest.fixture(scope="session")
def root():
    return ROOT


@pytest.fixture
def plan_tree(tmp_path, zone_ports):
    """Repo test folders (tests/...) and a zone's own kind folders (zone/tests/...), for test-one's plan."""
    return fake_tree(zone_ports.files, tmp_path, {
        **dict.fromkeys((
            "tests/unit/test_b.py", "tests/unit/conftest.py", "tests/unit/__init__.py",
            "tests/unit/c.sh", "tests/unit/notes.txt", "tests/integration/test_e2e.py",
            "tests/validation/test_rate.py", "tests/name_of.py", "tests/zone-guard.sh",
            "tests/run.sh", "zone/tests/test_tool.py", "zone/tests/guard.sh",
            "zone/tests/integration/test_flow.py", "zone/tests/integration/conftest.py",
            "zone/integration/land-not-kind.py"), ""),
        **dict.fromkeys((
            "tests/unit/land-a.py", "tests/integration/land-flow.py", "tests/validation/land-docs.py",
            "zone/tests/integration/land-alpha.py", "zone/tests/unit/land-unit.py",
            "zone/tests/validation/land-docs.py", "zone/sub/tests/integration/land-deep.py"),
            'if __name__ == "__main__":\n    pass\n'),
    })


@pytest.fixture
def crate_tree(tmp_path, zone_ports):
    return fake_tree(zone_ports.files, tmp_path, {
        "crates/sink/Cargo.toml": '[package]\nname = "obs-sink"\n',
        "crates/sink/tests/flush.rs": "", "crates/sink/src/lib.rs": ""})


@pytest.fixture
def kinds_tree(tmp_path, zone_ports):
    """A package's shell tests (one reads its group itself) beside the repo's unit and integration scripts."""
    return fake_tree(zone_ports.files, tmp_path, {
        "pkg/tests/plain.sh": "echo ok\n",
        "pkg/tests/gated.sh": f'[ "${{{env_name("CODETEAM_TEST_GROUP")}:-unit}}" = validation ] || exit 0\n',
        "pkg/tests/run.sh": "echo manual\n", "pkg/tests/test_a.py": "def test_a(): pass\n",
        "tests/unit/land-a.py": 'if __name__ == "__main__":\n    pass\n',
        "tests/integration/land-b.py": 'if __name__ == "__main__":\n    pass\n'})


@pytest.fixture
def zone_ports(tmp_path):
    from dan.program.zone import LocalZone
    from dan.program.zone_rules import ZoneRules
    from dan.zone.ports import Ports
    ports = fake_ports(tmp_path, {"HOME": str(tmp_path)}, ZoneRules, Ports, child=_zone_child)
    ports.request_changes = partial(LocalZone.request_changes, ports)
    ports.request_base = partial(LocalZone.request_base, ports)
    ports.job_pid_alive = partial(LocalZone.job_pid_alive, ports)
    ports.held_ticket = partial(LocalZone.held_ticket, ports)
    return ports


@pytest.fixture
def cached_project(zone_ports):
    p = zone_ports
    root = p.cwd
    repo = str(root)
    p.env = {}
    p.files.ensure_folder(root / ".git")
    p.proc.programs["mark"] = lambda call: (0, Result(0))

    def edit(name, data):
        p.files.ensure_folder((root / name).parent)
        p.files.write_atomic(root / name, data)
        p.git.working(repo).files[name] = data.encode()

    def run(scope, ran):
        calls = len(p.proc.processes)
        args = ["--cached", "--key", "k " + (scope or "whole")]
        if scope:
            args.extend(["--scope", scope])
        assert cmd_test([*args, "--", "mark"], ports=p) == 0
        assert len(p.proc.processes) == calls + int(ran)

    edit("pk/A/Package.swift", 'let p = Package(dependencies: [.package(name: "B", path: "../B")], targets: [.target(name: "A", path: "Sources/A")])')
    edit("pk/A/rust/Cargo.toml", '[lib]\npath = "src/lib.rs"\n[dependencies]\nd = { path = "../../D" }\n')
    for name in ["pk/A/a.swift", "pk/B/b.swift", "pk/C/c.swift", "pk/D/d.rs", "docs/x.md", "README.md", "scripts/run", "Makefile"]:
        edit(name, name)
    p.git.stage(repo)
    p.git.commit(repo, "init")
    return edit, run


@pytest.fixture
def patch_zt(monkeypatch):
    from dan.zone import cmd_check, cmd_job_submit, cmd_test_run, record_hit

    def patch(name, value):
        def invoke(*args, ports, **kwargs):
            return value(*args, **kwargs)

        for module in (cmd_check, cmd_job_submit, cmd_test_run, record_hit):
            if hasattr(module, name):
                monkeypatch.setattr(module, name, invoke)
    return patch


@pytest.fixture
def checkout(zone_ports):
    return sample_checkout(zone_ports)


@pytest.fixture
def real_zone(tmp_path):
    repo = tmp_path / "wo" / "sample"
    repo.parent.mkdir(parents=True)
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("CODETEAM_", "GIT_", "PYTEST_")) and k != "GROUP"}
    env.update(HOME=str(tmp_path), ZONE_PYTHON=sys.executable)
    seed = tmp_path / "seed"
    subprocess.run(["git", "init", "-q", str(seed)], env=env, check=True)
    subprocess.run(["git", "-C", str(seed), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "-q", "--allow-empty", "-m", "initial"], env=env, check=True)
    subprocess.run(["git", "-C", str(seed), "worktree", "add", "-q", "--detach", str(repo)], env=env, check=True)
    tool = [sys.executable, str(ROOT / "bin" / "zone-tool")]

    def run(*args):
        return subprocess.run([*tool, *args], cwd=repo, env=env, text=True, capture_output=True)

    return repo, env, run


@pytest.fixture
def runner(zone_ports):
    import itertools

    from dan.model.process import Result
    from dan.testing.zone import Checkout, QueueRunner

    p = zone_ports
    p.cwd = Path("/work/team-x/repo")
    p.git.init(str(p.cwd))
    p.env = {
        env_name("CODETEAM_SESSION"): "S1",
        "PATH": "/bin",
        "ZONE_CHECK": "0",
        env_name("CODETEAM_BUILDQ_LAUNCH"): "kick",
        env_name("CODETEAM_BUILDQ_TICK"): "0.2",
        env_name("CODETEAM_BUILDQ_START_WAIT"): "1",
        env_name("CODETEAM_BUILDQ_STALE"): "60",
    }
    tokens = itertools.count()
    p.nonce = lambda size: f"{next(tokens):0{2 * size}x}"
    p.proc.programs["true"] = lambda call: (0, Result(0))
    p.proc.programs["false"] = lambda call: (0, Result(1))
    p.proc.programs["tmutil"] = lambda call: pytest.fail("queue invoked tmutil")
    return QueueRunner(Checkout(p, {"pkg/Package.swift": "", "NOTES.md": "a"}))
