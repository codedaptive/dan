"""G7 check output and failure attribution contracts."""
import importlib
import re
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_g7_check")


@pytest.mark.parametrize("output,code,attribution", [
    pytest.param("error[E0425]: x\n --> crates/b/src/x.rs:3:1\n", 1,
                 "G7 check: fails in crates/b (b)", id="folder"),
    pytest.param("error: could not compile\n", 1,
                 "G7 check: the failure names no reached folder: it is the batch's (a, b)", id="batch"),
])
def test_cmd_g7_check(monkeypatch, capsys, output, code, attribution):
    run = Mock(return_value=subprocess.CompletedProcess([], code, stdout=output))
    monkeypatch.setattr(cl.subprocess, "run", run)
    team = SimpleNamespace(zones={"a": ["crates/a"], "b": ["crates/b"]})
    args = SimpleNamespace(folders=["a=crates/a", "b=crates/b"])

    with pytest.raises(SystemExit) as exit_info:
        cl.cmd_g7_check(team, args)
    assert exit_info.value.code == code
    run.assert_called_once()
    call = run.call_args
    assert call.args[0] == [str(cl.HERE / "zone-tool"), "check", "."]
    assert call.kwargs["env"]["CODETEAM_OWNS"] == "crates/a:crates/b"
    assert call.kwargs["stdout"] == subprocess.PIPE
    assert call.kwargs["stderr"] == subprocess.STDOUT
    assert call.kwargs["text"] is True
    printed = capsys.readouterr().out
    assert printed.startswith(output)
    assert attribution in printed.splitlines()
    assert "G7 check: fails in crates/a (a)" not in printed.splitlines()
    assert re.search(r"^G7 check: wall time \d+\.\d s$", printed, re.MULTILINE)
    assert printed.index(attribution) < printed.index("G7 check: wall time ")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
