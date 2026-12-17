# codechi:test zit
import sys
from unittest.mock import Mock

import pytest
from dan.ports.session import ManifestPorts
from dan.runtime.check_manifests import main


@pytest.mark.parametrize("problem", ["unsupported history", None])
def test_refuse_manifest_history(shared_files, tmp_path, capsys, problem):
    folder = tmp_path / "teams"
    shared_files.ensure_folder(folder)
    shared_files.write_text(folder / "a.toml", 'product = "a"')
    shared_files.write_text(folder / "b.toml", "invalid")
    ports = ManifestPorts(stdout=lambda: sys.stdout, files=shared_files, here=tmp_path / "bin", session_team=Mock(),
                          landing_team=Mock(), history_problem=Mock(return_value=problem))
    assert main(ports, []) == 1
    output = capsys.readouterr().out
    assert "b.toml (TOML)" in output
    assert ("a.toml (history): JjError: unsupported history" in output) == bool(problem)
    assert ports.session_team.call_count == ports.landing_team.call_count == int(not problem)
    if not problem:
        ports.landing_team.assert_called_once_with(str(folder / "a.toml"), create=False)
