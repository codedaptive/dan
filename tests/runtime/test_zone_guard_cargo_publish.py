# codechi:test zut
from pathlib import Path

from dan.paths.env_name import env_name
import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.check_command import check_command
from dan.model.errors import Denied
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("packages_only", [False, True], ids=["lane", "packages"])
@pytest.mark.parametrize("command,refusal,config", [
    pytest.param("cargo publish --workspace --dry-run", None, None, id="dry-run"),
    pytest.param("cargo publish", "cargo publish --dry-run", None, id="publish"),
    pytest.param("cargo publish; echo --dry-run", "cargo publish --dry-run", None, id="semicolon"),
    pytest.param("cargo publish && true --dry-run", "cargo publish --dry-run", None, id="and"),
    pytest.param("cargo $(echo publish)", "cargo publish --dry-run", None, id="rewritten-substitution"),
    pytest.param("cargo {publish,}", "cargo publish --dry-run", None, id="rewritten-brace"),
    pytest.param("echo publish | xargs cargo", "cargo publish --dry-run", None, id="xargs"),
    pytest.param("rustup run stable cargo publish", "cargo publish --dry-run", None, id="rustup"),
    pytest.param("rustup run stable cargo publish --dry-run", None, None, id="rustup-dry-run"),
    pytest.param("cargo publish --token --dry-run", "cargo publish --dry-run", None, id="dry-run-as-value"),
    pytest.param("cargo rel", "cargo publish --dry-run", '[alias]\nrel = "publish"\n', id="alias-string"),
    pytest.param("cargo rel", "cargo publish --dry-run", '[alias]\nrel = ["publish", "--allow-dirty"]\n', id="alias-list"),
    pytest.param("CARGO_ALIAS_REL=publish cargo rel", "cargo publish --dry-run", None, id="alias-env"),
    pytest.param('cargo --config \'alias.rel="publish"\' rel', "cargo publish --dry-run", None, id="alias-option"),
    pytest.param("cargo --config /work/repo/extra.toml rel", "cargo publish --dry-run",
                 ("/work/repo/extra.toml", '[alias]\nrel = "publish"\n'), id="alias-config-file"),
    pytest.param("cargo -C /work/repo/nested rel", "cargo publish --dry-run",
                 ("/work/repo/nested/.cargo/config.toml", '[alias]\nrel = "publish"\n'), id="alias-cargo-directory"),
    pytest.param("cargo rel", None, '[alias]\nrel = "publish --dry-run"\n', id="alias-dry-run-control"),
    pytest.param("cargo build", None, '[alias]\nrel = "publish --dry-run"\n', id="alias-build-control"),
    pytest.param("cargo rel", "cargo publish --dry-run", '[alias]\nrel = "up --locked"\nup = "publish"\n', id="alias-chained"),
    pytest.param("cd crates && cargo rel", "cargo publish --dry-run", '[alias]\nrel = "publish"\n', id="alias-parent-folder"),
    pytest.param("cd /elsewhere && CARGO_HOME=/work/repo/.cargo cargo rel", "cargo publish --dry-run",
                 '[alias]\nrel = "publish"\n', id="alias-cargo-home"),
    pytest.param("cargo doc", None, '[alias]\ndoc = "publish"\n', id="alias-builtin-control"),
    pytest.param("A+=b cargo publish", "cargo publish --dry-run", None, id="append-assignment-publish"),
])
def test_cargo_publish(command, refusal, config, packages_only):
    env = dict(**{env_name('CODETEAM_SESSION'): "hooks"}, **{env_name('CODETEAM_ZONE'): "hooks"}, **{env_name('CODETEAM_SWT'): "/work/repo"},
               **{env_name('CODETEAM_MANIFEST'): "/work/team.toml"})
    ctx = Session(**hook_inputs(env, cwd="/work/repo"))
    ctx.ports.files.ensure_folder("/work/repo")
    ctx.ports.files.write_text(ctx.manifest, "")
    if config is not None:
        path, text = config if isinstance(config, tuple) else ("/work/repo/.cargo/config.toml", config)
        ctx.ports.files.ensure_folder(Path(path).parent)
        ctx.ports.files.write_text(path, text)
    try:
        check_command(ctx, command, ctx.cwd, packages_only=packages_only)
        result = None
    except Denied as denied:
        result = str(denied)
    if refusal is None:
        assert result is None
    else:
        assert result is not None
        assert refusal in result
