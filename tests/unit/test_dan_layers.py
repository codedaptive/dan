# codechi:test zit
"""Check every Dan source file, including imports inside functions."""
from pathlib import Path

import pytest

from dan.layers import layer_index, violations
from dan.paths.testfile_rules import misplaced_test_modules

DAN = Path(__file__).resolve().parents[2] / "lib/dan"


def test_plugin_loaded(pytestconfig):
    plugin = pytestconfig.pluginmanager.getplugin("dan.testing")
    assert plugin.KIND == "testing"


@pytest.fixture(scope="module")
def layer_sources():
    # Only package declarations are needed to index cross-batch imports.
    files = {p.relative_to(DAN).as_posix(): p.read_bytes() if p.name == "__init__.py" else None
             for p in DAN.rglob("*.py")}
    return files, layer_index(files), (DAN / "layers_allowlist.txt").read_text().splitlines()


BATCHES = 32


@pytest.mark.parametrize("batch", range(BATCHES))
def test_dan_layers(layer_sources, batch):
    files, index, allowlist = layer_sources
    sources = {path: files[path] if files[path] is not None else (DAN / path).read_bytes()
               for path in sorted(files)[batch::BATCHES]}
    assert not (errors := violations(sources, allowlist, index=index)), "\n".join(errors)


def test_layer_batches_keep_import_targets_and_stale_exceptions():
    files = {"__init__.py": 'KIND = "root"', "team/__init__.py": 'KIND = "logic"',
             "team/job.py": "from dan.adapters import git", "adapters/__init__.py": 'KIND = "adapters"',
             "adapters/git.py": "", "team/other.py": "import os"}
    allowed = "team/job.py:1 -> dan.adapters.git"
    stale = "missing.py:1 -> dan.adapters.git"
    index = layer_index(files)
    job = {"team/job.py": files["team/job.py"]}
    assert violations({"team/other.py": files["team/other.py"]}, [allowed], index=index) == []
    assert violations(job, [allowed, stale], index=index) == [f"stale allowlist entry: {stale}"]
    assert violations(job, index=index) == violations(files)
    assert "logic -> adapters" in violations(job, index=index)[0]


def test_runtime_module_names(pytestconfig):
    """Dan and pytest must both treat modules outside test folders as production code."""
    contracts = DAN / "contracts"
    suites = set(contracts.glob("test_*.py"))
    fixtures = {contracts / "program" / p.name for p in suites}
    assert fixtures == set((contracts / "program").glob("test_*.py"))
    test_modules = suites | fixtures
    for folder in (contracts / "integration", contracts / "validation"):
        suites = set(folder.glob("test_*.py"))
        own = set((folder / "program").glob("test_*.py"))
        assert {p.name for p in own} <= {p.name for p in suites}
        assert all(folder / "program" / p.name in own or contracts / "program" / p.name in fixtures
                   for p in suites)
        test_modules.update(suites, own)
    modules = (p.relative_to(DAN).as_posix() for p in DAN.rglob("*.py") if p not in test_modules)
    offenders = misplaced_test_modules(modules, pytestconfig.getini("python_files"))
    assert not offenders, f"Rename these modules or move them into a test folder: {offenders}"


def example(statement, allowlist=(), *, source="team"):
    files = {
        "__init__.py": 'KIND = "root"',
        "model/__init__.py": 'KIND = "data"\nraise AssertionError',
        "manifest/__init__.py": 'KIND = "pure"',
        "ports/git.py": "",
        "ports/clock.py": "",
        "adapters/git.py": "",
        "adapters/clock.py": "",
    }
    for kind in ("adapters", "ports", "testing", "fakes", "contracts"):
        files[f"{kind}/__init__.py"] = f'KIND = "{kind}"'
    for name in ("team", "lists", "patrol", "scheduler", "deck", "cli", "zone", "hooks",
                 "buildq", "wujiflow", "runtime", "landing", "seat"):
        files[f"{name}/__init__.py"] = 'KIND = "logic"'
    module = "adapters/git" if source == "adapters" else f"{source}/run"
    files[f"{module}.py"] = "def run():\n    " + statement
    return violations(files, allowlist)


@pytest.mark.parametrize("statement", ["import dan.model", "from .. import model", "import pathlib",
                                       "importlib.import_module('pathlib')"])
def test_allowed_import(statement):
    assert example(statement) == []


@pytest.mark.parametrize("statement", ["import os, dan.adapters.git", "from dan.adapters import git",
                                       "from ..adapters.git import status", "from dan import adapters"])
def test_forbidden_import(statement):
    error, = example(statement)
    assert "team/run.py:2" in error
    assert "logic -> adapters" in error
    assert "use dan.ports" in error


@pytest.mark.parametrize("statement", [
    "importlib.import_module('dan.model')", "__import__('dan.adapters.git')",
    "from importlib import import_module as load; load(name='dan.model')",
    "importlib.util.spec_from_file_location('other', path)",
    "importlib.util.spec_from_file_location(name='other', location=path)",
    "importlib.machinery.SourceFileLoader('x', path)",
    "from importlib.machinery import SourceFileLoader as L; L('x', path)",
    "zipimport.zipimporter(archive)",
    "machinery.SourcelessFileLoader('x', path=folder / 'x.pyc')",
    "ExtensionFileLoader('x', 'lib/dan/adapters/git.py')", "spec.loader.exec_module(module)",
])
def test_dynamic_import(statement):
    error, = example(statement)
    assert "logic -> dynamic" in error
    edge = error.split(" (logic ->")[0]
    assert example(statement, [edge]) == []


@pytest.mark.parametrize("source,lower,refused", [
    ("lists", "team", "patrol"), ("patrol", "lists", "scheduler"), ("scheduler", "patrol", "deck"),
    ("deck", "scheduler", "cli"), ("cli", "team", "deck"),
    ("hooks", "zone", "buildq"), ("wujiflow", "zone", "hooks"), ("wujiflow", "buildq", "runtime"),
    ("runtime", "wujiflow", "landing"), ("landing", "runtime", "hooks"),
    ("scheduler", "seat", "deck"), ("runtime", "seat", "landing"), ("team", "seat", "lists"),
])
def test_logic_order(source, lower, refused):
    assert example(f"from .. import {lower}", source=source) == []
    error, = example(f"import dan.{refused}", source=source)
    assert "logic -> logic" in error


@pytest.mark.parametrize("source,target", [("zone", "hooks"), ("zone", "buildq"), ("buildq", "zone"),
                                           ("seat", "scheduler"), ("seat", "runtime"), ("seat", "team")])
def test_logic_roots_are_independent(source, target):
    error, = example(f"import dan.{target}", source=source)
    assert "logic -> logic" in error


@pytest.mark.parametrize("statement", ["import pytest", "importlib.import_module('pytest')", "__import__('pytest')"])
def test_third_party_import(statement):
    error, = example(statement)
    assert "logic -> external" in error


def test_missing_kind():
    with pytest.raises(AssertionError, match="team/__init__.py: declare KIND"):
        violations({"__init__.py": 'KIND = "root"', "team/__init__.py": ""})


def test_wave_notes_cannot_allow_an_import():
    note = "# W8 team/run.py:2 -> dan.adapters.git"
    error, = example("import dan.adapters.git", [note])
    assert "logic -> adapters" in error


def test_allowlist_matches_only_the_named_edge():
    error, = example("import dan.adapters.git, dan.lists", {"team/run.py:2 -> dan.adapters.git"})
    assert "dan.lists" in error


@pytest.mark.parametrize("target", ["dan.adapters.git", "dan.model"])
def test_stale_allowlist(target):
    edge = f"team/run.py:2 -> {target}"
    assert example("import dan.model", [edge]) == [f"stale allowlist entry: {edge}"]


@pytest.mark.parametrize("target,allowed", [("ports.git", True), ("ports.clock", True), ("adapters.clock", False),
                                           ("model", True), ("manifest", True), ("team", False)])
def test_adapter_uses_ports(target, allowed):
    errors = example(f"import dan.{target}", source="adapters")
    assert (not errors) == allowed


@pytest.mark.parametrize("target", ["model", "manifest", "ports", "fakes", "contracts", "adapters", "team"])
def test_testing_dependencies(target):
    errors = example(f"import dan.{target}", source="testing")
    assert bool(errors) == (target in {"adapters", "team"})


@pytest.mark.parametrize("target", ["pytest", "requests", "dan.adapters.git", "dan.fakes"])
def test_contract_dependencies(target):
    assert bool(example(f"import {target}", source="contracts")) == (target != "pytest")


@pytest.mark.parametrize("group,plugins,allowed", [
    ("", '["dan.contracts.program.git"]', True), ("", '("dan.contracts.program.git",)', True),
    ("", '["dan.contracts.program.clock"]', False), ("", '["dan.adapters.git"]', False),
    ("", '["dan.contracts.program.git", "elsewhere"]', False), ("", "computed()", False),
    ("", '["dan.contracts.program.git"]\npytest_plugins.append("other")', False),
    ("/integration", '["dan.contracts.integration.program.git"]', True),
    ("/integration", '["dan.contracts.program.git"]', False),
])
def test_contract_plugin(group, plugins, allowed):
    files = {"__init__.py": 'KIND = "root"', "contracts/__init__.py": 'KIND = "contracts"',
             "contracts/program/__init__.py": 'KIND = "program"', "contracts/program/git.py": "",
             "contracts/program/clock.py": "", f"contracts{group}/__init__.py": 'KIND = "contracts"',
             f"contracts{group}/program/__init__.py": 'KIND = "program"',
             f"contracts{group}/program/git.py": "", f"contracts{group}/git.py": f"pytest_plugins = {plugins}"}
    assert (not violations(files)) == allowed


@pytest.mark.parametrize("group,module,target,allowed", [
    ("integration", "conftest", "dan.contracts.integration.program.git", True),
    ("integration", "conftest", "dan.contracts.program.git", False),
    ("integration", "git", "dan.contracts.integration.program.git", False),
])
def test_contract_group_import(group, module, target, allowed):
    files = {"__init__.py": 'KIND = "root"', "contracts/__init__.py": 'KIND = "contracts"',
             "contracts/program/__init__.py": 'KIND = "program"', "contracts/program/git.py": "",
             f"contracts/{group}/__init__.py": 'KIND = "contracts"',
             f"contracts/{group}/program/__init__.py": 'KIND = "program"',
             f"contracts/{group}/program/git.py": "", f"contracts/{group}/{module}.py": f"import {target}"}
    assert (not violations(files)) == allowed


def test_bytecode_stays_in_pytest_temp(tmp_path_factory):
    import os
    import sys

    assert Path(sys.pycache_prefix).parent == tmp_path_factory.getbasetemp()
    assert os.environ["PYTHONPYCACHEPREFIX"] == sys.pycache_prefix
