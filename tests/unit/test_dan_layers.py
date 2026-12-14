"""Check every Dan source file, including imports inside functions."""
from pathlib import Path

import pytest

from dan.layers import violations
from dan.paths.testfile_rules import misplaced_test_modules

DAN = Path(__file__).resolve().parents[2] / "lib/dan"


def test_plugin_loaded(pytestconfig):
    plugin = pytestconfig.pluginmanager.getplugin("dan.testing")
    assert plugin.KIND == "testing"


def test_dan_layers():
    files = {p.relative_to(DAN).as_posix(): p.read_bytes() for p in DAN.rglob("*.py")}
    allowlist = (DAN / "layers_allowlist.txt").read_text().splitlines()
    assert not (errors := violations(files, allowlist)), "\n".join(errors)


def test_runtime_module_names(pytestconfig):
    """Dan and pytest must both treat modules outside test folders as production code."""
    modules = (p.relative_to(DAN).as_posix() for p in DAN.rglob("*.py"))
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
                 "buildq", "wujiflow", "runtime", "landing"):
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
])
def test_logic_order(source, lower, refused):
    assert example(f"from .. import {lower}", source=source) == []
    error, = example(f"import dan.{refused}", source=source)
    assert "logic -> logic" in error


@pytest.mark.parametrize("source,target", [("zone", "hooks"), ("zone", "buildq"), ("buildq", "zone")])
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


@pytest.mark.parametrize("plugins,allowed", [
    ('["dan.contracts.program.git"]', True), ('("dan.contracts.program.git",)', True),
    ('["dan.contracts.program.clock"]', False), ('["dan.adapters.git"]', False),
    ('["dan.contracts.program.git", "elsewhere"]', False), ("computed()", False),
    ('["dan.contracts.program.git"]\npytest_plugins.append("other")', False),
])
def test_contract_plugin(plugins, allowed):
    files = {"__init__.py": 'KIND = "root"', "contracts/__init__.py": 'KIND = "contracts"',
             "contracts/program/__init__.py": 'KIND = "program"', "contracts/program/git.py": "",
             "contracts/program/clock.py": "", "contracts/git.py": f"pytest_plugins = {plugins}"}
    assert (not violations(files)) == allowed
