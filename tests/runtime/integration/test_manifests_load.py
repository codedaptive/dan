# codechi:test zit
import pytest


@pytest.mark.parametrize("lab", [True, False])
def test_manifest_tiers(runtime_session, shared_files, tmp_path, lab):
    manifest = tmp_path / "demo.toml"
    mode = "lab" if lab else "factory"
    shared_files.write_text(manifest, f'product="demo"\nrepo="~/repo"\nbase="main"\nmode="{mode}"\n')
    team = runtime_session.Team(manifest)
    assert team.repo == tmp_path / "repo"
    assert team.root == tmp_path / "devlop/demo-team"
    assert team.tiers() == (["design"] if lab else ["design", "integration", "exchange"])
    assert team.target == ("main" if lab else team.exchange)
