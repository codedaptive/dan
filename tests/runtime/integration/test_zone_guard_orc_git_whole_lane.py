# codechi:test rit
import json
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("command,state,exit_code,token", [
    pytest.param("git rm -r .", "clean", 2, "git rm on `.`", id="whole-rm-root-holds-private"),
    pytest.param("git rm -r :/", "clean", 2, "git rm on `:/`", id="whole-rm-top-holds-private"),
    pytest.param("git mv . ../moved", "clean", 2, "git mv on `.`", id="whole-mv-root-holds-private"),
    pytest.param("git add .", "untracked", 2, "git add on `.`", id="whole-add-root-untracked-private"),
    pytest.param("git add private", "untracked", 2, "git add on `private`", id="whole-add-untracked-private-folder"),
    pytest.param("git add private/file", "untracked", 2, "git add on `private/file`", id="whole-add-untracked-private-file"),
    pytest.param("git add -f .", "ignored", 2, "git add on `.`", id="whole-add-force-ignored-private"),
    pytest.param("git add .", "ignored", 0, None, id="whole-add-ignored-private"),
    pytest.param("git add .", "deleted", 2, "git add on `.`", id="whole-add-root-deleted-private"),
    pytest.param("git rm -r .", "deleted", 2, "git rm on `.`", id="whole-rm-root-deleted-private"),
    pytest.param("git add :/", "untracked", 2, "git add on `:/`", id="whole-add-top-untracked-private"),
    pytest.param("git add .", "clean", 0, None, id="whole-add-root-clean-private"),
    pytest.param("git add *", "untracked", 2, "git add on `*`", id="whole-add-glob-holds-private"),
    pytest.param("git rm -r *", "clean", 2, "git rm on `*`", id="whole-rm-glob-holds-private"),
    pytest.param("git add src/*", "untracked", 0, None, id="whole-add-unrelated-glob"),
    pytest.param("git add .", "git-fails", 2, "git add on `.`", id="whole-add-git-fails"),
    pytest.param("git rm -r .", "git-fails", 2, "git rm on `.`", id="whole-rm-git-fails"),
    pytest.param("git mv . ../moved", "git-fails", 2, "git mv on `.`", id="whole-mv-git-fails"),
    pytest.param("git add src/x", "untracked", 0, None, id="whole-add-unrelated-path"),
    pytest.param("git mv src/x .", "untracked", 0, None, id="whole-mv-destination-holds-private"),
    pytest.param("git add -A", "untracked", 2, "git add on `:/`", id="whole-add-all-untracked"),
    pytest.param("git add -u", "deleted", 2, "git add on `:/`", id="whole-add-update-deleted"),
    pytest.param("git add --all", "untracked", 2, "git add on `:/`", id="whole-add-long-all-untracked"),
    pytest.param("git add --update", "deleted", 2, "git add on `:/`", id="whole-add-long-update-deleted"),
    pytest.param("git add -fA", "untracked", 2, "git add on `:/`", id="whole-add-cluster-all-untracked"),
    pytest.param("git add -uv", "deleted", 2, "git add on `:/`", id="whole-add-cluster-update-deleted"),
    pytest.param("git add -A", "clean", 0, None, id="whole-add-all-clean"),
    pytest.param("git add -A src/x", "untracked", 0, None, id="whole-add-all-explicit-path"),
    pytest.param("cd src && git add -A", "untracked", 2, "git add on `:/`", id="whole-add-all-subfolder"),
    pytest.param('git add "$X"', "clean", 2, "git add on `$X`", id="whole-add-dollar"),
    pytest.param("git add ':(top)$X'", "clean", 2, "git add on `:(top)$X`", id="whole-add-top-dollar"),
    pytest.param('git rm "src/$X"', "clean", 2, "git rm on `src/$X`", id="whole-rm-dollar"),
    pytest.param('git mv "src/$X" src/y', "clean", 2, "git mv on `src/$X`", id="whole-mv-dollar"),
    pytest.param("git add -A ':!src'", "untracked", 2, "git add on `:/`", id="whole-add-all-exclude-src"),
    pytest.param("git add -A ':!private'", "untracked", 0, None, id="whole-add-all-exclude-private"),
    pytest.param("git add -A ':!private'", "secret-untracked", 2, "git add on `:/`",
                 id="whole-add-all-exclude-private-secret-untracked"),
    pytest.param("git add -A ':!private/other'", "untracked", 2, "git add on `:/`",
                 id="whole-add-all-exclude-private-other"),
    pytest.param("git add ':!src'", "untracked", 2, "git add on `:/`", id="whole-add-exclude-src"),
    pytest.param("cd src && git add -A ':(exclude)x'", "untracked", 2, "git add on `:/`",
                 id="whole-add-all-exclude-subfolder"),
    pytest.param("git add -A ':^src'", "untracked", 2, "git add on `:/`", id="whole-add-all-exclude-caret-src"),
    pytest.param("git rm -r ':!src'", "clean", 2, "git rm on `:/`", id="whole-rm-exclude-src"),
    pytest.param("git rm -r ':!private'", "clean", 2, "git rm on `:/`", id="whole-rm-exclude-private"),
    pytest.param("git add --pathspec-from-file=list", "clean", 2, "git add on `--pathspec-from-file=list`",
                 id="whole-add-pathspec-file-equals"),
    pytest.param("git add --pathspec-from-file list", "clean", 2, "git add on `--pathspec-from-file`",
                 id="whole-add-pathspec-file-space"),
    pytest.param("git add --pathspec-from=list", "clean", 2, "git add on `--pathspec-from=list`",
                 id="whole-add-pathspec-from-equals"),
    pytest.param("git add --pathspec-fr list", "clean", 2, "git add on `--pathspec-fr`",
                 id="whole-add-pathspec-fr-space"),
    pytest.param("git add --pathspec-file-nul --pathspec-from-file=list", "clean", 2,
                 "git add on `--pathspec-file-nul`", id="whole-add-pathspec-file-nul"),
    pytest.param('git add --pathspec-from-file="$F"', "clean", 2, "cannot read which paths the file names",
                 id="whole-add-pathspec-file-dollar"),
    pytest.param("git rm --pathspec-from-file=list", "clean", 2, "git rm on `--pathspec-from-file=list`",
                 id="whole-rm-pathspec-file-equals"),
    pytest.param("git rm --cached --pathspec-fr list", "clean", 2, "git rm on `--pathspec-fr`",
                 id="whole-rm-pathspec-fr-space"),
    pytest.param("git add -- --pathspec-from-file=list", "clean", 0, None, id="whole-add-pathspec-after-dashdash"),
])
def test_pretool_whole_lane_holding_orchestrator_path(
    run_hook, whole_lane_team, failing_guarded_git, command, state, exit_code, token
):
    root, env = whole_lane_team
    private = root / "private"
    secret = root / "secret"
    src = root / "src"
    private.mkdir()
    secret.mkdir()
    src.mkdir()
    try:
        (private / "file").write_text("private\n")
        (secret / "file").write_text("secret\n")
        (src / "x").write_text("source\n")

        def configure(ctx):
            git = ctx.ports.git
            git.stage(str(root))
            git.commit(str(root), "fixture")
            if state in ("untracked", "secret-untracked", "ignored"):
                target = "secret/file" if state == "secret-untracked" else "private/file"
                git.remove_files(str(root), (target,), index_only=True)
                git.commit(str(root), "untrack fixture")
                if state == "ignored":
                    git.working(str(root)).files[".gitignore"] = b"private\n"
            elif state in ("deleted", "git-fails"):
                (private / "file").unlink()
                private.rmdir()
                ctx.ports.files.remove_tree(private)
                del git.working(str(root)).files["private/file"]
                if state == "git-fails":
                    ctx.ports.guarded = failing_guarded_git(git)

        payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(root)}
        result = run_hook(HOOK, ["pretool"], input=json.dumps(payload), env=dict(env), configure=configure)
        log = Path(env["HOME"]) / ".claude/audit/hook-events.log"
        assert not log.exists() or "error_fail_open" not in log.read_text()
        assert result.returncode == exit_code, result.stderr
        if token:
            assert token in result.stderr
            if "--pathspec-" in command:
                assert "cannot read which paths the file names" in result.stderr
            elif "$" in token:
                assert "no $" in result.stderr
            else:
                assert "orchestrator" in result.stderr
                assert "orchestrator_owns" in result.stderr
        else:
            assert result.stderr == ""
    finally:
        (private / "file").unlink(missing_ok=True)
        (secret / "file").unlink(missing_ok=True)
        (src / "x").unlink(missing_ok=True)
        if private.exists():
            private.rmdir()
        secret.rmdir()
        src.rmdir()
