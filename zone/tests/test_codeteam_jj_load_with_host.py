"""Tests for loading a child module with a live host namespace."""

import importlib.util
from pathlib import Path
import sys
import types
import typing

import pytest


_SPEC = importlib.util.spec_from_file_location(
    "codeteam_jj_load_with_host_test",
    Path(__file__).resolve().parents[2] / "share" / "codeteam_jj_load_with_host.py",
)
_loader = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_loader)


def test_return_annotation_is_module_type():
    assert typing.get_type_hints(_loader.codeteam_jj_load_with_host).get("return") is types.ModuleType


def test_old_loader_name_is_not_available():
    assert not hasattr(_loader, "load_with_host")


def test_returned_object_is_module(tmp_path):
    child = tmp_path / "child.py"
    child.write_text("value = 1\n")

    module = _loader.codeteam_jj_load_with_host(child, {})

    assert isinstance(module, types.ModuleType)


def test_non_python_suffix_raises_import_error_with_path(tmp_path):
    child = tmp_path / "child.txt"
    child.write_text("value = 1\n")

    with pytest.raises(ImportError) as exc_info:
        _loader.codeteam_jj_load_with_host(child, {})

    assert exc_info.value.path == str(child)


def test_two_loads_of_same_file_return_distinct_modules(tmp_path):
    child = tmp_path / "child.py"
    child.write_text("value = 1\n")

    first = _loader.codeteam_jj_load_with_host(child, {})
    second = _loader.codeteam_jj_load_with_host(child, {})

    assert first is not second


def test_existing_host_value_is_looked_up_again_after_replacement(tmp_path):
    child = tmp_path / "child.py"
    child.write_text("def read():\n    return host.x\n")
    namespace = {"x": "before"}
    module = _loader.codeteam_jj_load_with_host(child, namespace)

    assert module.read() == "before"
    namespace["x"] = "after"
    assert module.read() == "after"


def test_host_sees_key_added_after_load(tmp_path):
    child = tmp_path / "child.py"
    child.write_text("def read():\n    return host.x\n")
    namespace = {}
    module = _loader.codeteam_jj_load_with_host(child, namespace)

    namespace["x"] = "added"
    assert module.read() == "added"


def test_host_is_available_when_module_executes(tmp_path):
    child = tmp_path / "child.py"
    child.write_text("class E(host.Base):\n    pass\n")

    class Base:
        pass

    module = _loader.codeteam_jj_load_with_host(child, {"Base": Base})
    assert issubclass(module.E, Base)


def test_missing_host_attribute_raises_attribute_error(tmp_path):
    child = tmp_path / "child.py"
    child.write_text("def read():\n    return host.missing\n")
    module = _loader.codeteam_jj_load_with_host(child, {})

    with pytest.raises(AttributeError):
        module.read()
    assert getattr(module.host, "missing", None) is None
    assert not hasattr(module.host, "missing")


def test_loaded_module_has_file_stem_as_name_without_registration(tmp_path):
    child = tmp_path / "host_view_unique_child.py"
    child.write_text("value = 1\n")
    assert "host_view_unique_child" not in sys.modules

    module = _loader.codeteam_jj_load_with_host(child, {})
    assert module.__name__ == "host_view_unique_child"
    assert "host_view_unique_child" not in sys.modules


def test_two_loads_of_same_file_have_independent_host_namespaces(tmp_path):
    child = tmp_path / "child.py"
    child.write_text("def read():\n    return host.x\n")
    first_namespace = {"x": "first"}
    second_namespace = {"x": "second"}
    first = _loader.codeteam_jj_load_with_host(child, first_namespace)
    second = _loader.codeteam_jj_load_with_host(child, second_namespace)

    assert first.read() == "first"
    assert second.read() == "second"
    first_namespace["x"] = "changed"
    assert first.read() == "changed"
    assert second.read() == "second"
