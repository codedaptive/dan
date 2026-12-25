# codechi:test zit
import json
from io import StringIO

import pytest

from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.ports.session import CheckPorts
from dan.runtime.check_team.setup import check


@pytest.mark.parametrize("land_integration,base_branch,other_name,other_branch,linked,expected", [
    pytest.param("", "branch refs/heads/integration", "other", "detached", True,
                 "  PASS v5: integration is checked out nowhere but the base checkout or the team's integration folder", id="base-holds"),
    pytest.param("", "branch refs/heads/main", "other", "branch refs/heads/integration", False,
                 "  FIX  v5: integration is checked out nowhere but the base checkout or the team's integration folder", id="other-holds"),
    pytest.param("", "branch refs/heads/main", "other", "branch refs/heads/integration-1.x", False,
                 "  PASS v5: integration is checked out nowhere but the base checkout or the team's integration folder", id="prefix-branch"),
    pytest.param("", "branch refs/heads/main", "repo-int", "branch refs/heads/integration", False,
                 "  FIX  v5: integration is checked out nowhere but the base checkout or the team's integration folder", id="prefix-path"),
    pytest.param("", "detached","jj-integration", "branch refs/heads/integration", False,
                 "  PASS v5: integration is checked out nowhere but the base checkout or the team's integration folder", id="jj-holds-base-detached"),
    pytest.param("", "branch refs/heads/main", "elsewhere/jj-integration", "branch refs/heads/integration", False,
                 "  FIX  v5: integration is checked out nowhere but the base checkout or the team's integration folder", id="jj-elsewhere"),
    pytest.param("", "branch refs/heads/main", "jj-integration", "branch refs/heads/integration", False,
                 "  PASS v5: integration is checked out nowhere but the base checkout or the team's integration folder", id="jj-holds-base-main"),
    pytest.param("int-x", "branch refs/heads/main", "other", "branch refs/heads/int-x", False,
                 "  FIX  v5: int-x is checked out nowhere but the base checkout or the team's integration folder", id="land-integration"),
])
def test_check_team_integration_holder(tmp_path, shared_files, land_integration, base_branch, other_name, other_branch, linked, expected):
    files = shared_files
    real_repo = tmp_path / "repo"
    files.ensure_folder(real_repo)
    repo = tmp_path / "repo-link" if linked else real_repo
    if linked:
        files.symlink(repo, real_repo)
    manifest = tmp_path / "example.toml"
    files.write_text(manifest, f'product = "example"\nrepo = {json.dumps(str(repo))}\n'
                     'worktree_root = "~"\n[land]\nenabled = true\n'
                     + (f'integration = "{land_integration}"\n' if land_integration else ""))
    porcelain = (f"worktree {files.realpath(real_repo)}\nHEAD 0123456789abcdef\n{base_branch}\n\n"
                 f"worktree {files.realpath(tmp_path / other_name)}\nHEAD 0123456789abcdef\n{other_branch}\n")
    proc = FakeProc(files.clock, files=files)
    proc.programs.update({name: lambda request: (0, Result(0)) for name in ("make", "launchctl")})
    proc.programs["git"] = lambda request: (
        0, Result(0, porcelain.encode() if "worktree" in request.argv and "list" in request.argv else b""))
    out = StringIO()
    ports = CheckPorts(files=files, proc=proc, stdout=lambda: out, home=tmp_path,
                       root=tmp_path, catalog=tmp_path / "catalog", uid=0, env={},
                       package_checks=lambda repo, lanes: [], record_ignore_checks=lambda f: [],
                       failure=lambda: None, find_tool=lambda *a: None)
    check(ports, str(manifest), seats=lambda manifest: [])
    assert expected in out.getvalue().splitlines()
