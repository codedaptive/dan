# codechi:test rit
import json
import os
from pathlib import Path
import shlex

from contextlib import ExitStack

import pytest

from dan.adapters.files import LocalFiles
from test_zone_guard_run_hook import run_hook


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/harness-guard.py"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """The folders and manifest, built once for the module; harness puts back what a case changes."""
    base = tmp_path_factory.mktemp("harness-words").resolve()
    paths = {name: base / name for name in ("R", "S", "W", "O", "home")}
    for path in paths.values():
        path.mkdir()
    git_dir = paths["S"] / "repo" / ".git"
    git_dir.mkdir(parents=True)
    (git_dir / "HEAD").write_text("ref: refs/heads/main\n")
    (git_dir / "objects").mkdir()
    (git_dir / "refs").mkdir()
    paths["Q"] = paths["S"] / "repo" / "sub"
    paths["Q"].mkdir()
    paths["P"] = paths["S"] / "repo" / "fake"
    (paths["P"] / ".git").mkdir(parents=True)
    manifest = base / "moot.toml"
    manifest.write_text(f'product = "moot"\nworktree_root = "{paths["W"]}"\n')
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.pop("NOPE_UNSET_VAR", None)
    env.update(HOME=str(paths["home"]), CODETEAM_MANIFEST=str(manifest), CODETEAM_HOME=str(paths["R"]))
    return paths, env


@pytest.fixture
def harness(built):
    # The hook writes nothing; the brace cases make O/a, O/b and O/{a,b} (a folder, or a link to R): remove them.
    paths, env = built
    for name in ("{a,b}", "a", "b"):
        folder = paths["O"] / name
        if folder.is_symlink():
            folder.unlink()
        elif folder.exists():
            folder.rmdir()
    return paths, dict(env)


def guard_decision(harness, command):
    paths, env = harness
    result = run_hook(HOOK, input=json.dumps({
        "tool_name": "Bash",
        "tool_input": {"command": command.format(**{key: shlex.quote(str(path)) for key, path in paths.items()})},
        "cwd": str(paths["O"]),
    }), env=env, configure=lambda ctx: setattr(ctx.ports.files, "home", Path(env["HOME"])))
    assert result.returncode == 0, result.stderr
    output = json.loads(result.stdout) if result.stdout.strip() else {}
    return output.get("hookSpecificOutput", {}).get("permissionDecision", "allow")


@pytest.mark.parametrize("command,expected", [
    pytest.param("nice -z tee {R}/f", "deny", id="zrb3-u2-harness-nice-unknown"),
    pytest.param("sed -i 's/x$//' {S}/f", "allow", id="sed-script-single-outside"),
    pytest.param('sed -i "s/x$//" {S}/f', "allow", id="sed-script-double-outside"),
    pytest.param("perl -pi -e 's/a$//' {S}/f", "allow", id="perl-script-outside"),
    pytest.param("for f in {S}/a {S}/b; do rm $f; done", "allow", id="loop-outside"),
    pytest.param("echo rm $NOPE_UNSET_VAR", "allow", id="echo-words"),
    pytest.param("printf '%s\\n' rm $NOPE_UNSET_VAR", "allow", id="printf-words"),
    pytest.param("touch '{S}/{{1..300}}'", "allow", id="quoted-brace-range-outside"),
    pytest.param("sed -i 's/{{a,b}}$/x/' {S}/f", "allow", id="sed-quoted-braces-outside"),
    pytest.param("rm '$NOPE_UNSET_VAR/f'", "allow", id="single-quoted-variable"),
    pytest.param("cat > {S}/x.md <<'EOF'\nit's $NOPE_UNSET_VAR/f and rm {R}/x\nEOF",
                 "allow", id="quoted-heredoc-outside"),
    pytest.param("sed -i 's/x$//' {R}/f", "deny", id="sed-target-harness"),
    pytest.param("perl -pi -e 's/a$//' {R}/f", "deny", id="perl-target-harness"),
    pytest.param("sed -Ei 's/a/b/' {R}/f", "deny", id="sed-cluster-target-harness"),
    pytest.param("perl -pi.bak -e 's/a/b/' {R}/f", "deny", id="perl-suffix-target-harness"),
    pytest.param("for f in {S}/a {R}/b; do rm $f; done", "deny", id="loop-target-harness"),
    pytest.param("for f in $(ls {S}); do rm $f; done", "deny", id="loop-unknown-values"),
    pytest.param("echo rm $NOPE_UNSET_VAR > {R}/f", "deny", id="echo-redirect-harness"),
    pytest.param("echo $(rm {R}/x)", "deny", id="echo-substitution-harness"),
    pytest.param("echo 'rm {R}/x' | sh", "deny", id="echo-piped-write-harness"),
    pytest.param('echo "see {R}/zone/zone.mk" >> {S}/handoff.md', "allow", id="echo-append-harness-path-data"),
    pytest.param("printf '%s\\n' 'rm {R}/x' > {S}/notes.md", "allow", id="printf-redirect-harness-command-data"),
    pytest.param("echo 'rm {R}/x' >> {S}/f; echo done", "allow", id="echo-append-data-then-echo"),
    pytest.param('echo "see {S}/x" >> {R}/f', "deny", id="echo-append-harness-target"),
    pytest.param("echo 'rm {R}/x' > {S}/f | sh", "deny", id="echo-redirect-and-pipe-shell"),
    pytest.param("{{ echo 'rm {R}/x' >/dev/stdout; }} | sh", "deny", id="echo-stdout-group-pipe-shell"),
    pytest.param("export V={R}; echo $'it\\'s'; rm $V/x 'y'", "deny", id="ansi-quote-later-write"),
    pytest.param("for f in a; do sed -Ei 's/a/b/' {R}/f; done", "deny", id="loop-sed-cluster"),
    pytest.param("for f in a; do perl -pi.bak -e 's/a/b/' {R}/f; done", "deny", id="loop-perl-suffix"),
    pytest.param('sed -i "s/KEY=/KEY=$NOPE_UNSET_VAR/" {S}/f', "allow", id="sed-double-script-outside"),
    pytest.param('sed -i "s/KEY=/KEY=$NOPE_UNSET_VAR/" {R}/f', "deny", id="sed-double-script-harness"),
    pytest.param('perl -pi -e "s/a /$NOPE_UNSET_VAR/" {S}/f', "allow", id="perl-double-script-outside"),
    pytest.param("sed -i 's/a/b/w {R}/f' {S}/g", "deny", id="sed-script-write-harness"),
    pytest.param("sed -i 's/a/b/w $NOPE_UNSET_VAR/x' {S}/f", "deny", id="sed-script-write-unknown"),
    pytest.param("sed -i 's/a/b/w$NOPE_UNSET_VAR/x' {S}/f", "deny", id="sed-script-glued-write-unknown"),
    pytest.param("cd {R} && echo 'rm x' | sh", "deny", id="echo-relative-known-folder-harness"),
    pytest.param("cd $NOPE_UNSET_VAR; echo /tmp/x", "allow", id="echo-absolute-unknown-folder"),
    pytest.param("echo {R}/teams/moot.toml | xargs rm", "deny", id="echo-piped-xargs-rm-harness"),
    pytest.param("ls {R}/teams | xargs rm", "deny", id="ls-piped-xargs-rm-harness"),
    pytest.param("printf '%s\\n' {R}/teams/moot.toml | xargs rm", "deny", id="printf-piped-xargs-rm-harness"),
    pytest.param("echo {R}/bin/x | xargs -I{{}} sh -c 'rm {{}}'", "deny", id="echo-piped-xargs-shell-harness"),
    pytest.param("(cat <<'EOF'\nrm {R}/x\nEOF\n) | sh", "deny", id="quoted-heredoc-subshell-piped-harness"),
    pytest.param("{{ cat <<'EOF'\nrm {R}/x\nEOF\n}} | sh", "deny", id="quoted-heredoc-group-piped-harness"),
    pytest.param("( cat <<'EOF'\nrm {R}/x\nEOF\n) | sh", "deny", id="quoted-heredoc-subshell-spaced-piped-harness"),
    pytest.param("cat <<'EOF' > >(sh)\nrm {R}/x\nEOF", "deny", id="quoted-heredoc-process-substitution-harness"),
    pytest.param("sed -i 'sxaxbxw$NOPE_UNSET_VAR/x' {S}/f", "deny", id="sed-letter-delimiter-write-unknown"),
    pytest.param("cat > {S}/x <<'EOF'\n{R}/abs\nEOF\ngrep a b | wc -l", "allow", id="quoted-heredoc-later-pipe-outside"),
    pytest.param("cd {R} && sed -i 's/a/b/w out' {S}/f", "deny", id="sed-script-relative-write-harness"),
    pytest.param("cd $NOPE_UNSET_VAR; echo rm $NOPE_UNSET_VAR", "allow", id="echo-words-unknown-folder"),
    pytest.param("python3 - <<'EOF'\nimport os\nos.system(\"rm {R}/x\")\nEOF", "deny",
                 id="quoted-heredoc-interpreter-harness"),
    pytest.param("touch '{R}/{{a,b}}'", "deny", id="quoted-braces-target-harness"),
    pytest.param('rm "$NOPE_UNSET_VAR/f"', "deny", id="double-quoted-variable"),
    pytest.param("cat > {R}/x.md <<'EOF'\n$NOPE_UNSET_VAR/f\nEOF",
                 "deny", id="quoted-heredoc-target-harness"),
])
def test_harness_non_target_words(harness, command, expected):
    assert guard_decision(harness, command) == expected


@pytest.mark.parametrize("command,link,expected", [
    pytest.param("touch '{{a,b}}/f'", True, "deny", id="quoted-brace-link-harness"),
    pytest.param(r"touch \{{a,b\}}/f", True, "deny", id="escaped-brace-link-harness"),
    pytest.param("touch '{{a,b}}/f'", False, "allow", id="quoted-brace-real-directory"),
])
def test_harness_literal_brace_directory(harness, command, link, expected):
    paths, _ = harness
    (paths["O"] / "a").mkdir()
    (paths["O"] / "b").mkdir()
    literal = paths["O"] / "{a,b}"
    if link:
        literal.symlink_to(paths["R"], target_is_directory=True)
    else:
        literal.mkdir()
    assert guard_decision(harness, command) == expected


@pytest.mark.parametrize("protected,expected", [
    pytest.param(True, "deny", id="link-parent-harness"),
    pytest.param(False, "allow", id="link-parent-outside"),
])
def test_harness_symlink_parent_write(harness, protected, expected):
    paths, env = harness
    target = (paths["R"] if protected else paths["O"]) / "deep"
    target.mkdir()
    link = paths["O"] / "a"
    link.symlink_to(target, target_is_directory=True)
    try:
        result = run_hook(HOOK, input=json.dumps({
            "tool_name": "Bash", "tool_input": {"command": "touch a/../x"}, "cwd": str(paths["O"]),
        }), env=env, configure=lambda ctx: setattr(ctx.ports, "files", LocalFiles()))
        assert result.returncode == 0
        output = json.loads(result.stdout) if result.stdout.strip() else {}
        assert output.get("hookSpecificOutput", {}).get("permissionDecision", "allow") == expected
    finally:
        link.unlink()
        target.rmdir()


@pytest.mark.parametrize("manifest_text,base,folder,command,expected", [
    pytest.param("", "home", "devlop/team-probe/team/roles",
                 "touch {home}/devlop/team-probe/team/roles/x", "deny", id="stem-default"),
    pytest.param("worktree_root = [\n", "home", "devlop/team-probe/team/roles",
                 "touch {home}/devlop/team-probe/team/roles/x", "allow", id="unreadable-team-roles-open"),
    pytest.param("worktree_root = [\n", "home", "devlop/team-probe/team",
                 "touch {home}/devlop/team-probe/team/HALTED", "allow", id="unreadable-team-halted-open"),
    pytest.param("worktree_root = [\n", "R", "folder",
                 "touch {R}/folder/x", "deny", id="unreadable-ct-home-shut"),
    pytest.param("worktree_root = [\n", "home", ".local/bin",
                 "touch {home}/.local/bin/x", "deny", id="unreadable-home-bin-shut"),
    pytest.param('product = "other"\n', "home", "devlop/team-other/team/roles",
                 "touch {home}/devlop/team-other/team/roles/x", "allow", id="product-not-root"),
    pytest.param("worktree_root = {W}\n", "W", "team/roles",
                 "touch {W}/team/roles/x", "deny", id="explicit-root"),
    pytest.param("worktree_root = {W}\n", "home", "devlop/team-probe/team/roles",
                 "touch {home}/devlop/team-probe/team/roles/x", "allow", id="explicit-no-default"),
    pytest.param('worktree_root = ""\n', "home", "devlop/team-probe/team/roles",
                 "touch {home}/devlop/team-probe/team/roles/x", "deny", id="empty-default"),
    pytest.param('worktree_root = ""\n', "O", "team/roles",
                 "touch team/roles/x", "allow", id="empty-relative"),
    pytest.param('worktree_root = ""\n', "O", "team/roles",
                 "touch {O}/team/roles/x", "allow", id="empty-absolute"),
    pytest.param('worktree_root = "O"\n', "O", "team/roles",
                 "touch {O}/team/roles/x", "deny", id="relative-root"),
])
def test_harness_manifest_team_root(harness, manifest_text, base, folder, command, expected):
    paths, env = harness
    with ExitStack() as cleanup:
        directory = paths[base]
        for part in folder.split("/"):
            directory = directory / part
            directory.mkdir()
            cleanup.callback(directory.rmdir)
        manifest = paths["O"].parent / "probe.toml"
        manifest.write_text(manifest_text.format(W=json.dumps(str(paths["W"]))))
        cleanup.callback(manifest.unlink)
        env["CODETEAM_MANIFEST"] = str(manifest)
        assert guard_decision((paths, env), command) == expected
