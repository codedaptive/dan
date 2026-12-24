# codechi:test zit
"""Test-one's children keep the home path and RIT selector and drop session variables."""
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.zone.cmd_test_one import cmd_test_one


def test_test_one_child_environment_is_filtered(checkout):
    p = checkout.ports
    checkout.write("tests/t.sh", "exit 0\n")
    p.env.update({
        env_name("CODETEAM_MANIFEST"): str(p.cwd / "unused-team.toml"),
        env_name("CODETEAM_SESSION"): "Orc-Fixture",
        "HERDR_SESSION": "fixture",
        env_name("CODETEAM_HOME"): str(p.root),
        "EXPECT_HOME": str(p.root),
        env_name("CODETEAM_RIT_SELECTOR"): "rit_",
    })

    def shell(call):
        assert call.argv == ("bash", "tests/t.sh")
        assert not any(call.env.get(key) for key in (env_name("CODETEAM_MANIFEST"), env_name("CODETEAM_SESSION"), "HERDR_SESSION"))
        assert call.env[env_name("CODETEAM_HOME")] == call.env["EXPECT_HOME"] == str(p.root)
        assert call.env[env_name("CODETEAM_RIT_SELECTOR")] == "rit_"
        return 0, Result(0)

    p.proc.programs["bash"] = shell
    result = checkout.run(cmd_test_one, "tests")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "ok   tests/t.sh" in result.stdout
