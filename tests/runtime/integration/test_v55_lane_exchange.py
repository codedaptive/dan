# codechi:test zit
import pytest


@pytest.mark.parametrize(
    ("mode", "expected"),
    [("lab", None), ("factory", "root/exchange/repo-merge-exchange")],
    ids=["lab", "non-lab"],
)
def test_lane_exchange(runtime_session, shared_files, tmp_path, mode, expected):
    manifest = tmp_path / "team.toml"
    shared_files.ensure_folder(tmp_path)
    shared_files.write_text(
        manifest,
        f'product = "p"\nrepo = "{tmp_path}/repo"\nbase = "main"\n'
        f'worktree_root = "{tmp_path}/root"\nrepo_name = "repo"\n'
        f'integration = "merge/topic"\nmode = "{mode}"\n',
    )
    assert runtime_session.Team(manifest).lane_exchange() == (
        tmp_path / expected if expected is not None else None
    )
