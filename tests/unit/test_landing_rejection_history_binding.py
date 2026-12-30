import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.adapters.files import LocalFiles
from dan.landing.wo_trees.attempt_entry import attempt_entry
from dan.program.landing import LocalLanding, landing_ports


_MODULE = "dan.adapters.rejection_history_files"


@pytest.mark.parametrize("use_runtime", [False, True], ids=["local-files", "runtime-files"])
def test_landing_ports_binds_rejection_history_per_instance(monkeypatch, tmp_path, use_runtime):
    constructor = Mock(side_effect=lambda files: SimpleNamespace(files=files))
    module = ModuleType(_MODULE)
    module.RejectionHistoryFiles = constructor
    monkeypatch.setitem(sys.modules, _MODULE, module)
    runtimes = [SimpleNamespace(files=LocalFiles(), clock=object()) for _ in range(2)] if use_runtime else [None, None]

    first, second = (landing_ports(tmp_path, runtime=runtime) for runtime in runtimes)

    assert isinstance(first.files, LocalFiles) and isinstance(second.files, LocalFiles)
    assert first.files is not second.files
    if use_runtime:
        assert first.files is runtimes[0].files and second.files is runtimes[1].files
    assert constructor.call_count == 2
    assert first.rejection_history.files is first.files
    assert second.rejection_history.files is second.files
    assert first.rejection_history is not second.rejection_history


def test_landing_ports_without_published_rejection_history(monkeypatch, tmp_path, capsys):
    monkeypatch.setitem(sys.modules, _MODULE, None)

    ports = landing_ports(tmp_path)

    assert isinstance(ports.files, LocalFiles)
    assert ports.here == tmp_path
    with pytest.raises(SystemExit) as refusal:
        attempt_entry(ports, SimpleNamespace(root=tmp_path), "previous-order", "next-order")
    assert refusal.value.code == 3
    assert refusal.value.rule == "rejection-history-unavailable"
    diagnostic = capsys.readouterr().err
    assert "rejection-history-unavailable" in diagnostic
    assert "previous-order" in diagnostic


def test_landing_ports_propagates_transitive_missing_dependency(monkeypatch, tmp_path):
    module = ModuleType(_MODULE)

    def missing(name):
        if name == "RejectionHistoryFiles":
            raise ModuleNotFoundError("missing transitive dependency", name="shared_dependency")
        raise AttributeError(name)

    module.__getattr__ = missing
    monkeypatch.setitem(sys.modules, _MODULE, module)

    with pytest.raises(ModuleNotFoundError) as error:
        landing_ports(tmp_path)
    assert error.value.name == "shared_dependency"


def test_landing_ports_preserves_class_rejection_history(monkeypatch, tmp_path):
    history = object()
    constructor = Mock()
    module = ModuleType(_MODULE)
    module.RejectionHistoryFiles = constructor
    monkeypatch.setitem(sys.modules, _MODULE, module)
    monkeypatch.setattr(LocalLanding, "rejection_history", property(lambda self: history), raising=False)

    ports = landing_ports(tmp_path)

    assert isinstance(ports.files, LocalFiles)
    assert ports.rejection_history is history
    constructor.assert_not_called()
