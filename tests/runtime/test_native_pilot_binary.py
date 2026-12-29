# codechi:test zut
import math
from unittest.mock import Mock

import pytest

from dan.fakes.proc import FakeProc
from dan.model.harness.harness import Harness
from dan.model.process import Result
from dan.runtime.native_pilot_binary import native_pilot_binary


@pytest.mark.parametrize("harness", [Harness.AGY, Harness.GROK], ids=["agy", "grok"])
@pytest.mark.parametrize("case,reason,version_call", [
    pytest.param("success", None, True, id="recorded-binary"),
    pytest.param("absent", "record-error", False, id="absent-record"),
    pytest.param("empty-path", "record-error", False, id="no-explicit-record"),
    pytest.param("invalid", "record-error", False, id="invalid-record"),
    pytest.param("unrecorded", "unrecorded", False, id="other-harness-only"),
    pytest.param("boolean", "unrecorded", False, id="no-binary-entry"),
    pytest.param("relative", "binary-missing", False, id="relative-binary"),
    pytest.param("missing", "binary-missing", False, id="missing-binary"),
    pytest.param("nonexec", "binary-missing", False, id="nonexecutable-binary"),
    pytest.param("nonzero", "version-failed", True, id="version-nonzero"),
    pytest.param("process-error", "version-failed", True, id="version-process-error"),
])
def test_native_pilot_binary(shared_files, tmp_path, harness, case, reason, version_call):
    files = shared_files
    binary = tmp_path / harness.value
    record_path = tmp_path / "pilot.toml"
    other = "grok" if harness == Harness.AGY else "agy"
    record = {
        "exists": case != "absent",
        "harness": {harness.value: case == "boolean", other: True},
        "harness_bin": {other: {"path": "/other/bin", "version": "1"}},
    }
    if case not in ("unrecorded", "boolean"):
        path = "relative/bin" if case == "relative" else str(binary)
        record["harness_bin"][harness.value] = {"path": path, "version": "1"}
    read_record = Mock(side_effect=ValueError("invalid record") if case == "invalid" else None,
                       return_value=record)
    if case not in ("missing", "relative"):
        files.write_text(binary, "", mode=0o644 if case == "nonexec" else 0o755)

    proc = FakeProc(files.clock, files=files)
    if case != "process-error":
        proc.programs[str(binary)] = lambda call: (0, Result(1 if case == "nonzero" else 0, b"version"))
    proc.run = Mock(wraps=proc.run)
    record_arg = "" if case == "empty-path" else record_path
    if reason is None:
        assert native_pilot_binary(harness, str(record_arg), files=files, proc=proc,
                                   read_record=read_record) == str(binary)
    else:
        with pytest.raises(ValueError) as exc:
            native_pilot_binary(harness, record_arg, files=files, proc=proc, read_record=read_record)
        assert str(exc.value) == f"{harness.value}-unavailable: {reason}"

    if case == "empty-path":
        read_record.assert_not_called()
    else:
        read_record.assert_called_once_with(str(record_arg) if reason is None else record_arg, files=files)
    assert proc.run.call_count == int(version_call)
    if version_call:
        call = proc.run.call_args
        argv = call.args[0] if call.args else call.kwargs["argv"]
        assert list(argv) == [str(binary), "--version"]
        timeout = call.kwargs.get("timeout")
        assert timeout is not None and 0 < timeout < math.inf
