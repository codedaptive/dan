# codechi:test zut
from dan.paths.env_name import env_name
import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.check_command import check_command
from dan.model.errors import Denied
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("packages_only", [False, True], ids=["lane", "packages"])
@pytest.mark.parametrize("command,allowed", [
    pytest.param("cargo publish --workspace --dry-run", True, id="dry-run"),
    pytest.param("cargo publish", False, id="publish"),
    pytest.param("cargo publish; echo --dry-run", False, id="semicolon"),
    pytest.param("cargo publish && true --dry-run", False, id="and"),
    pytest.param("cargo $(echo publish)", False, id="rewritten-substitution"),
    pytest.param("cargo {publish,}", False, id="rewritten-brace"),
    pytest.param("echo publish | xargs cargo", False, id="xargs"),
    pytest.param("rustup run stable cargo publish", False, id="rustup"),
    pytest.param("rustup run stable cargo publish --dry-run", True, id="rustup-dry-run"),
    pytest.param("cargo publish --token --dry-run", False, id="dry-run-as-value"),
])
def test_cargo_publish(command, allowed, packages_only):
    env = dict(**{env_name('CODETEAM_SESSION'): "hooks"}, **{env_name('CODETEAM_ZONE'): "hooks"}, **{env_name('CODETEAM_SWT'): "/work/repo"},
               **{env_name('CODETEAM_MANIFEST'): "/work/team.toml"})
    ctx = Session(**hook_inputs(env, cwd="/work/repo"))
    ctx.ports.files.ensure_folder("/work/repo")
    ctx.ports.files.write_text(ctx.manifest, "")
    if allowed:
        assert check_command(ctx, command, ctx.cwd, packages_only=packages_only) is None
    else:
        with pytest.raises(Denied) as denied:
            check_command(ctx, command, ctx.cwd, packages_only=packages_only)
        assert "cargo publish" in str(denied.value)
