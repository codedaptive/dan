# codechi:test zit
import json
from io import StringIO

import pytest

from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.ports.session import CheckPorts
from dan.runtime.check_team.setup import check


@pytest.mark.parametrize("catalog,missing,remote,remote_line", [
    pytest.param(True, None, "", None, id="bundle-complete"),
    pytest.param(True, "agents/beta.md", "", None, id="bundle-missing-agent"),
    pytest.param(False, None, "", None, id="generator-without-catalog"),
    pytest.param(True, None, "origin https://user:tok@github.com/o/r.git (fetch)",
                 "  PASS remote origin https://github.com/o/r.git", id="remote-credentials"),
])
def test_check_team_bundle_home(tmp_path, shared_files, catalog, missing, remote, remote_line):
    files = shared_files
    manifest = tmp_path / "example.toml"
    files.write_text(manifest, f'product = "example"\nrepo = {json.dumps(str(tmp_path))}\n'
                     f'worktree_root = {json.dumps(str(tmp_path))}\n')
    home = tmp_path / "team" / "claude"
    files.ensure_folder(home)
    recorded = {"agents": ["alpha.md", "beta.md"], "skills": ["zone-tests"],
                "rules": ["product.md"], "commands": ["custom.md"],
                "hooks": ["effort-ladders.json"], ".": ["models.json"]}
    if catalog:
        files.write_text(home / "catalog.json", json.dumps({
            "product": "example", "catalog_commit": "0123456789abcdef0123456789abcdef01234567",
            "installed_at": "2026-01-01T00:00:00", "files": recorded,
        }))
        for folder, names in recorded.items():
            for name in names:
                path = home / folder / name
                if f"{folder}/{name}" != missing:
                    files.ensure_folder(path if folder == "skills" else path.parent)
                    if folder != "skills":
                        files.write_text(path, "installed")
    proc = FakeProc(files.clock, files=files)
    proc.programs["make"] = lambda request: (0, Result(0))
    proc.programs["git"] = lambda request: (0, Result(
        0, remote.encode() if tuple(request.argv[3:]) == ("remote", "-v") else b""))
    out = StringIO()
    ports = CheckPorts(files=files, proc=proc, stdout=lambda: out, home=tmp_path,
                       root=tmp_path, catalog=tmp_path / "catalog", uid=0, env={},
                       package_checks=lambda repo, lanes: [], record_ignore_checks=lambda f: [],
                       failure=lambda: None, find_tool=lambda *a: None)
    check(ports, str(manifest), seats=lambda manifest: [])
    lines = out.getvalue().splitlines()
    if remote_line:
        assert [line for line in lines if line.startswith("  PASS remote ")] == [remote_line]
        assert all("tok" not in line for line in lines)
    fixes = [line for line in lines if line.startswith("  FIX ")]
    if catalog:
        if missing:
            assert any("bundle file agents/beta.md" in line for line in fixes)
        else:
            assert "  PASS agents bundle installed from catalog 0123456789abcdef0123456789abcdef01234567" in lines
        for folder, names in recorded.items():
            for name in names:
                label = name if folder == "." else f"{folder}/{name}"
                if label != missing:
                    assert any(line.startswith("  PASS ") and label in line for line in lines)
        assert not any(token in line for line in fixes for token in
                       ("v4 build", "codegraph", "capture-metrics.sh", "prepare-for-compact.md"))
    else:
        assert any("v4 build" in line for line in fixes)
