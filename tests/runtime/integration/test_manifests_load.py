# codechi:test zit
import pytest


@pytest.mark.parametrize("mode,extra,integration", [
    pytest.param("factory", "", "integration", id="plain"),
    pytest.param("lab", "", "trunk", id="lab"),
    pytest.param("factory", '[land]\nintegration = "int-x"\n', "int-x", id="land-integration"),
])
def test_manifest_tiers(runtime_session, shared_files, tmp_path, mode, extra, integration):
    manifest = tmp_path / "demo.toml"
    shared_files.write_text(manifest, f'product="demo"\nrepo="~/repo"\nbase="trunk"\nmode="{mode}"\n{extra}')
    team = runtime_session.Team(manifest)
    lab = mode == "lab"
    assert team.repo == tmp_path / "repo"
    assert team.root == tmp_path / "devlop/demo-team"
    assert team.tiers() == (["design"] if lab else ["design", "integration", "exchange"])
    assert team.target == ("trunk" if lab else team.exchange)
    assert team.integration == integration
    assert team.backup_prefix == "refs/backup/"
