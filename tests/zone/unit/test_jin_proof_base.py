# codechi:test zut
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from dan.paths.env_name import env_name
from dan.zone.enqueue import _same_prove
from dan.zone.jin_proof_base import jin_proof_base


@pytest.fixture
def managed(zone_ports, tmp_path):
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_atomic(manifest, f'worktree_root = "{tmp_path}"\nbase = "develop-1.2.x"\n[land]\njin = 2\n')
    zone_ports.env[env_name("CODETEAM_MANIFEST")] = str(manifest)
    zone_ports.wuji_git = Mock()
    return zone_ports


@pytest.mark.parametrize("issue", ["valid", "wrong-tree", "stale", "missing"])
def test_request_base(managed, tmp_path, issue):
    root = tmp_path / "wo" / "shared" / "adapter"
    record = tmp_path / "land" / "wo" / "adapter.json"
    info = dict(zone="shared", tree=str(root), base="old", zone_boundary="start")
    if issue == "wrong-tree":
        info["tree"] = "other"
    if issue != "missing":
        managed.files.ensure_folder(record.parent)
        managed.files.write_atomic(record, json.dumps(info))
    shared = {"HEAD", "refs/heads/zone/shared"}
    managed.wuji_git.merge_bases.side_effect = lambda repo, *pair, **_: ["merge"] if set(pair) == shared else []
    ancestors = set() if issue == "stale" else {("start", "merge"), ("start", "HEAD"), ("merge", "HEAD")}
    managed.wuji_git.is_ancestor.side_effect = lambda repo, older, newer: (older, newer) in ancestors
    if issue == "valid":
        assert jin_proof_base(root, ports=managed) == "merge"
    else:
        with pytest.raises((ValueError, OSError)):
            jin_proof_base(root, ports=managed)


@pytest.mark.parametrize("folder", ["jj-integration", "zwt/shared"])
def test_versioned_base(managed, tmp_path, folder):
    root = tmp_path / folder
    managed.wuji_git.merge_bases.return_value = ["fork"]
    assert jin_proof_base(root, ports=managed) == "fork"
    managed.wuji_git.merge_bases.assert_called_once_with(str(root), "HEAD", "refs/heads/develop-1.2.x", first=True)


def test_different_bases_do_not_share_ticket():
    job = dict(kind="run", state="running", worktree="/wo/shared/adapter", jin_base="a")
    assert _same_prove(job, job.copy())
    assert not _same_prove(job, dict(job, jin_base="b"))


def test_work_order_comparison_changes_ticket_identity():
    job = dict(kind="run", state="queued", worktree="/wo/shared/adapter")
    assert not _same_prove(job, dict(job, jin_base="new"))


def test_unmanaged_root_keeps_jin_default(managed, tmp_path):
    assert jin_proof_base(tmp_path / "outside", ports=managed) is None


def test_fallback_pins_same_base(managed, tmp_path):
    from dan.model.errors import JinError
    from dan.zone.run_proof import run_proof
    managed.wuji_git.merge_bases.return_value = ["fork"]
    managed.jin = Mock()
    managed.jin.start_prove.side_effect = JinError("stop after capturing request")
    assert run_proof(tmp_path / "zwt/shared", lambda: False, ports=managed) == 2
    assert managed.jin.start_prove.call_args.kwargs["base"] == "fork"


@pytest.mark.parametrize("folder", ["wo/shared/adapter", "zwt/shared", "jj-integration"])
@pytest.mark.parametrize("manifest", [None, "[land]\njin = 2", 'worktree_root = "/wrong"'])
def test_selected_managed_jin_requires_matching_root(managed, tmp_path, folder, manifest):
    if manifest is None:
        managed.env[env_name("CODETEAM_MANIFEST")] = str(tmp_path / "gone.toml")
    else:
        managed.files.write_atomic(tmp_path / "team.toml", manifest)
    with pytest.raises(ValueError, match="worktree_root"):
        jin_proof_base(tmp_path / folder, ports=managed)


@pytest.mark.parametrize("setting", ["", 'worktree_root = ""'])
def test_implicit_landing_root(managed, tmp_path, setting):
    managed.files.write_atomic(tmp_path / "team.toml", setting + "\n[land]\njin = 2\n")
    root = Path(managed.files.expanduser("~/devlop/team-team")) / "zwt/shared"
    managed.wuji_git.merge_bases.return_value = ["fork"]
    assert jin_proof_base(root, ports=managed) == "fork"
    managed.wuji_git.merge_bases.assert_called_once_with(str(root), "HEAD", "refs/heads/main", first=True)


def test_jin_disabled_after_selection(managed, tmp_path):
    managed.files.write_atomic(tmp_path / "team.toml", f'worktree_root = "{tmp_path}"\n[land]\njin = 0\n')
    with pytest.raises(ValueError, match="cannot verify Jin"):
        jin_proof_base(tmp_path / "zwt/shared", ports=managed)
    managed.wuji_git.merge_bases.assert_not_called()
