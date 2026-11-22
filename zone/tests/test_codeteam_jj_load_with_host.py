"""Tests for loading a child module with a live host namespace."""

import sys
import types

from codeteam_jj_load_with_host import codeteam_jj_load_with_host
import pytest


def test_returns_unregistered_module_named_after_file(tmp_path):
    child = tmp_path / "host_view_unique_child.py"
    child.write_text("value = 1\n")
    assert "host_view_unique_child" not in sys.modules

    module = codeteam_jj_load_with_host(child, {})
    assert isinstance(module, types.ModuleType)
    assert (module.__name__, module.value) == ("host_view_unique_child", 1)
    assert "host_view_unique_child" not in sys.modules


def test_non_python_suffix_raises_import_error_with_path(tmp_path):
    child = tmp_path / "child.txt"
    child.write_text("value = 1\n")

    with pytest.raises(ImportError) as exc_info:
        codeteam_jj_load_with_host(child, {})

    assert exc_info.value.path == str(child)


@pytest.mark.parametrize("namespace,initial,updated", [
    pytest.param({"x": "before"}, "before", "after", id="replacement"),
    pytest.param({}, None, "added", id="addition"),
])
def test_host_sees_namespace_updates(tmp_path, namespace, initial, updated):
    child = tmp_path / "child.py"
    child.write_text("def read():\n    return host.x\n")
    module = codeteam_jj_load_with_host(child, namespace)

    if initial is not None:
        assert module.read() == initial
    namespace["x"] = updated
    assert module.read() == updated


def test_host_is_available_when_module_executes(tmp_path):
    child = tmp_path / "child.py"
    child.write_text("class E(host.Base):\n    pass\n")

    class Base:
        pass

    module = codeteam_jj_load_with_host(child, {"Base": Base})
    assert issubclass(module.E, Base)


def test_missing_host_attribute_raises_attribute_error(tmp_path):
    child = tmp_path / "child.py"
    child.write_text("def read():\n    return host.missing\n")
    module = codeteam_jj_load_with_host(child, {})

    with pytest.raises(AttributeError):
        module.read()
    assert getattr(module.host, "missing", None) is None
    assert not hasattr(module.host, "missing")


def test_two_loads_of_same_file_have_independent_host_namespaces(tmp_path):
    child = tmp_path / "child.py"
    child.write_text("def read():\n    return host.x\n")
    first_namespace = {"x": "first"}
    second_namespace = {"x": "second"}
    first = codeteam_jj_load_with_host(child, first_namespace)
    second = codeteam_jj_load_with_host(child, second_namespace)

    assert first.read() == "first"
    assert second.read() == "second"
    first_namespace["x"] = "changed"
    assert first.read() == "changed"
    assert second.read() == "second"
