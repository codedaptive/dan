"""Shared zone checkouts, group inputs and fake dependencies."""
from pathlib import Path

import pytest
from dan.testing.zone import fake_ports, fake_tree, sample_checkout

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def root():
    return ROOT


@pytest.fixture
def plan_tree(tmp_path, zone_ports):
    """Repo test folders (tests/...) and a zone's own kind folders (zone/tests/...), for test-one's plan."""
    return fake_tree(zone_ports.files, tmp_path, dict.fromkeys((
        "tests/unit/land-a.py", "tests/unit/test_b.py", "tests/unit/conftest.py", "tests/unit/__init__.py",
        "tests/unit/c.sh", "tests/unit/notes.txt", "tests/integration/land-flow.py", "tests/integration/test_e2e.py",
        "tests/validation/land-docs.py", "tests/validation/test_rate.py", "tests/name_of.py", "tests/zone-guard.sh",
        "tests/run.sh", "zone/tests/test_tool.py", "zone/tests/guard.sh", "zone/tests/integration/land-alpha.py",
        "zone/tests/integration/test_flow.py", "zone/tests/integration/conftest.py", "zone/tests/unit/land-unit.py",
        "zone/tests/validation/land-docs.py", "zone/integration/land-not-kind.py",
        "zone/sub/tests/integration/land-deep.py", "pkgbuild/build/test_b.py", "pkgbuild/dist/test_d.py",
        "pkgbuild/venv/test_v.py"), ""))


@pytest.fixture
def kinds_tree(tmp_path, zone_ports):
    """A package's shell tests (one reads its group itself) beside the repo's unit and integration scripts."""
    return fake_tree(zone_ports.files, tmp_path, {
        "pkg/tests/plain.sh": "echo ok\n",
        "pkg/tests/gated.sh": '[ "${CODETEAM_TEST_GROUP:-unit}" = validation ] || exit 0\n',
        "pkg/tests/run.sh": "echo manual\n", "pkg/tests/test_a.py": "def test_a(): pass\n",
        "tests/unit/land-a.py": "", "tests/integration/land-b.py": ""})


@pytest.fixture
def cargo_tree(tmp_path, zone_ports):
    return fake_tree(zone_ports.files, tmp_path, {
        "team.toml": '[land]\nroot_files = []',
        "Cargo.toml": '[workspace]\nmembers = ["crates/*"]\n',
        "crates/atlas/Cargo.toml": '[package]\nname = "zz-renamed"\n',
        "crates/borealis/Cargo.toml": '[package]\nname = "yy-renamed"\n',
        "crates/atlas/tests/api/main.rs": '#[test] fn api() {}',
        "crates/atlas/tests/db/main.rs": '#[tokio::test] async fn db() {}',
        "crates/atlas/tests/other.rs": '#[test] fn other() {}',
        "crates/atlas/tests/helpers/x.rs": '#[test] fn helper() {}',
        "crates/atlas/tests/fixtures/data.json": '{}',
        "crates/atlas/tests/fixtures/mod.rs": 'fn helper() {}',
        "crates/atlas/embedded/Cargo.toml": '[package]\nname = "embedded"\n',
        "crates/borealis/tests/sibling.rs": '#[test] fn sibling() {}',
    })


@pytest.fixture
def zone_ports(tmp_path):
    from dan.program.zone_rules import ZoneRules
    from dan.zone.ports import Ports
    return fake_ports(tmp_path, {"HOME": str(tmp_path)}, ZoneRules, Ports)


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
def bin_dan_sources():
    return dict.fromkeys((
        "bin/dan/test_root.py", "bin/dan/contracts/integration/test_contract.py",
        "bin/dan/contracts/integration/program/test_program.py", "bin/dan/contracts/validation/test_contract.py",
        "bin/dan/integration/tests/test_flow.py", "bin/dan/landing/validation/notes.txt",
    ), "")


@pytest.fixture
def checkout(zone_ports):
    return sample_checkout(zone_ports)


@pytest.fixture
def runner(zone_ports):
    import itertools

    from dan.model.process import Result
    from dan.testing.zone import Checkout, QueueRunner

    p = zone_ports
    p.cwd = p.cwd / "team-x/repo"
    p.git.init(str(p.cwd))
    p.env = dict(CODETEAM_SESSION="S1", PATH="/bin", ZONE_CHECK="0", CODETEAM_BUILDQ_LAUNCH="kick",
                 CODETEAM_BUILDQ_TICK="0.2", CODETEAM_BUILDQ_START_WAIT="1", CODETEAM_BUILDQ_STALE="60")
    tokens = itertools.count()
    p.nonce = lambda size: f"{next(tokens):0{2 * size}x}"
    p.proc.programs["true"] = lambda call: (0, Result(0))
    p.proc.programs["false"] = lambda call: (0, Result(1))
    p.proc.programs["tmutil"] = lambda call: pytest.fail("queue invoked tmutil")
    return QueueRunner(Checkout(p, {"pkg/Package.swift": "", "NOTES.md": "a"}))
