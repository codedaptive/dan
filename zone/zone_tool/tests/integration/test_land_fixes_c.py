"""zone-tool test-one's children keep CODETEAM_HOME and the RIT selector (D525) and drop the session's variables."""


def test_test_one_child_environment_is_filtered(cli_repo, root):
    repo, env, tool, _ = cli_repo
    (repo / "tests").mkdir()
    (repo / "tests" / "t.sh").write_text(
        '[ -z "$CODETEAM_MANIFEST" ] && [ -z "$CODETEAM_SESSION" ] && [ -z "$HERDR_SESSION" ] '
        '&& [ "$CODETEAM_HOME" = "$EXPECT_HOME" ] && [ "$CODETEAM_RIT_SELECTOR" = rit_ ]\n')
    env.update(CODETEAM_MANIFEST=str(repo / "unused-team.toml"), CODETEAM_SESSION="Orc-Fixture",
               HERDR_SESSION="fixture", CODETEAM_HOME=str(root), EXPECT_HOME=str(root), CODETEAM_RIT_SELECTOR="rit_")
    result = tool("test-one", "tests")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "ok   tests/t.sh" in result.stdout
