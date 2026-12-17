# codechi:test zit
from types import SimpleNamespace
from unittest.mock import Mock, call
from dan.integration.refresh_lanes import refresh_lanes
from dan.testing.landing_folders import folder_case


def test_refresh_lanes(tmp_path):
    ok = SimpleNamespace(returncode=0, stdout="", stderr="")
    rows = [
        ("changed", ["teams/sample.toml"], ["main"], ok, 1, "command"),
        ("unchanged", ["teams/other.toml"], ["main"], ok, 0, ""),
        ("outside", ["../outside.toml"], ["outside"], ok, 0, ""),
        ("duplicate", ["teams/sample.toml"], ["main", "alias"], ok, 1, ""),
        ("nonzero", ["teams/sample.toml"], ["main"],
         SimpleNamespace(returncode=1, stdout="stdout-tail", stderr="stderr-tail"), None, "nonzero"),
        ("oserror", ["teams/sample.toml"], ["main"], OSError("cannot start"), None, "cannot start"),
        ("two-successes", ["teams/sample.toml", "teams/other.toml"], ["main", "other"], ok, 2, ""),
    ]
    for case, changed, names, response, count, detail in rows:
        ports = folder_case(tmp_path)
        repo = tmp_path / "repo"
        manifest, codeteam = repo / "teams/sample.toml", repo / "bin/codeteam"
        paths = {"main": manifest, "outside": tmp_path / "outside.toml",
                 "alias": repo / "teams" / ".." / "teams" / "sample.toml", "other": repo / "teams" / "other.toml"}
        ports.proc.capture = run = Mock(side_effect=response) if isinstance(response, Exception) else Mock(return_value=response)
        messages = refresh_lanes(repo, changed, [paths[name] for name in names], codeteam, ports=ports)
        if count is not None:
            assert messages == [] and run.call_count == count, case
        else:
            assert len(messages) == 1 and str(manifest) in messages[0], case
            if detail == "nonzero":
                assert "stderr-tail" in messages[0] or "stdout-tail" in messages[0], case
            else:
                assert detail in messages[0], case
        if detail == "command":
            assert run.call_args_list == [call([str(codeteam), "sync-lanes", str(manifest)])], case
