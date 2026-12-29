import pytest

from dan.runtime.commands import Commands


@pytest.mark.parametrize(
    "argv, expected",
    [
        pytest.param(["team.toml", "approval.toml"], ("approval.toml", None), id="default-install"),
        pytest.param(["team.toml", "approval.toml", "--install-path", "custom.toml"],
                     ("approval.toml", "custom.toml"), id="install-override"),
        pytest.param(["team.toml"], "missing", id="profile-required"),
        pytest.param(["--help"], "help", id="help"),
    ],
)
def test_codex_trust_copy_command_parser(argv, expected, capsys):
    if isinstance(expected, tuple):
        args = Commands.parse(None, ["codex-trust-copy", *argv])
        assert args.cmd == "codex-trust-copy"
        assert args.manifest == "team.toml"
        assert (args.approval_profile, args.install_path) == expected
        return
    with pytest.raises(SystemExit) as result:
        Commands.parse(None, ["codex-trust-copy", *argv])
    output = capsys.readouterr()
    if expected == "missing":
        assert result.value.code == 2
        assert "approval" in output.err.lower()
    else:
        assert result.value.code == 0
        assert "approval" in output.out.lower()
        assert "--install-path" in output.out
        assert "~/.codeteam/install.toml" in output.out
