# codechi:test rit
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES
import json
import os
from pathlib import Path
import shlex

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("session,command,workshop,expected,root", [
    pytest.param(*case.values, "set", marks=case.marks, id=case.id) for case in [
    pytest.param("Kong", "echo x >&docs/design/x.md", True, 2, id="rework-redirect-dup-design"),
    pytest.param("Kong", "echo x >& docs/adr/0001.md", True, 2, id="rework-redirect-dup-adr"),
    pytest.param("Kong", "echo x <> docs/design/x.md", True, 2, id="rework-redirect-readwrite"),
    pytest.param("Kong", "echo x 2>&1", True, 0, id="rework-redirect-fd"),
    pytest.param("Kong", "install -gstaff /tmp/a docs/design/x.md", True, 2, id="r3-kong-install-group"),
    pytest.param("Kong", "cp -St.bak /tmp/a docs/design/x.md", True, 2, id="r3-kong-cp-suffix"),
    pytest.param("Kong", "cp -t docs/design /tmp/a", True, 2, id="rework-cp-target-short"),
    pytest.param("Kong", "cp --target-directory=docs/design /tmp/a", True, 2, id="rework-cp-target-long"),
    pytest.param("Kong", "rsync -t /tmp/a /tmp/b", True, 0, id="rework-rsync-times"),
    pytest.param("Kong", "rsync --log-file=docs/design/x.md a /tmp/b", True, 2, id="kong-rsync-log-file"),
    pytest.param("Kong", "rsync --log-file=~/docs/design/x.md ~/docs/design/x.md /tmp/b",
                 ["~/docs/design/x.md"], 2, id="kong-rsync-log-file-tilde-twice"),
    pytest.param("Kong", "sed -i --expression=s/a/b/ docs/design/x.md", True, 2, id="rework-sed-expression-long"),
    pytest.param("Kong", "sed -i -es/a/b/ docs/design/x.md", True, 2, id="rework-sed-expression-short"),
    pytest.param("Kong", "sed --in-place=.bak -e s/a/b/ docs/design/x.md", True, 2, id="rework-sed-inplace-long"),
    pytest.param("Kong", "rsync -a /tmp/stage/ docs/", True, 2, id="rework-rsync-ancestor"),
    pytest.param("Kong", "rsync -a /tmp/stage/ /tmp/out/", True, 0, id="rework-rsync-outside"),
    pytest.param("Kong", "sudoedit docs/design/x.md", True, 2, id="rework-sudoedit"),
    pytest.param("Kong", "patch docs/design/x.md $TMPDIR/fix.diff", True, 2, id="rework-patch-file"),
    pytest.param("Kong", "git apply $TMPDIR/fix.diff", True, 2, id="rework-git-apply"),
    pytest.param("Kong", "echo docs/design/x.md | xargs rm", True, 2, id="rework-xargs-rm"),
    pytest.param("Designer-Dan", "patch docs/design/x.md $TMPDIR/fix.diff", True, 0, id="rework-designer-patch-file"),
    pytest.param("Designer-Dan", "cat $TMPDIR/missing.diff | patch -p1", True, 0, id="rework-designer-patch-unreadable"),
    pytest.param("Kong", "rm docs/design/x.md", True, 2, id="kong-rm-design"),
    pytest.param("Kong", "rm {team}/wo/Widget/stray.sh", True, 0, id="position-kong-stray"),
    pytest.param("Kong", "rm -rf {plain}", True, 2, id="kong-rm-plain-dir-workshop"),
    pytest.param("orc", "rm -rf {plain}", True, 2, id="orc-rm-plain-dir-workshop"),
    pytest.param("Kong", "rm -rf {plain_empty}", True, 0, id="kong-rm-plain-dir-no-workshop"),
    pytest.param("Kong", "rm {plain}/notes.txt", True, 0, id="kong-rm-plain-file"),
    pytest.param("Designer-Dan", "rm -rf {plain}", True, 0, id="designer-rm-plain-dir"),
    pytest.param("Docs-Dan", "rm -rf {plain}", True, 0, id="docs-rm-plain-dir"),
    pytest.param("Kong", "git restore docs/adr/0001.md", True, 2, id="kong-restore-adr"),
    pytest.param("Kong", "git restore -- docs/{design,adr}/x.md", True, 2, id="kong-restore-braces"),
    pytest.param("Kong", "rm -rf docs/{design,adr}/x.md", True, 2, id="kong-rm-braces"),
    pytest.param("Kong", "git add docs/design/x.md" + "{,a}" * 9, True, 2, id="kong-add-brace-overflow"),
    pytest.param("Kong", "git restore -- $UNSET_X/docs/design/x.md", True, 2, id="kong-restore-unresolved"),
    pytest.param("Designer-Dan", "rm -rf $UNSET_X/docs/design", True, 0, id="designer-rm-unresolved"),
    pytest.param("Kong", "rm -rf docs", True, 2, id="kong-rm-docs"),
    pytest.param("Kong", "rm -rf $UNSET_X/docs/design", True, 2, id="kong-rm-unresolved-workshop"),
    pytest.param("Kong", "rm -rf $TMPDIR/x", True, 0, id="kong-rm-set-tmpdir"),
    pytest.param("Kong", "echo x > $TMPDIR/y", True, 0, id="kong-redirect-set-tmpdir"),
    pytest.param("Kong", "TMPDIR=docs/design; rm -rf $TMPDIR/x", True, 2, id="kong-rm-assigned-tmpdir"),
    pytest.param("Kong", 'rm -rf docs/design "x', True, 2, id="kong-unclosed-design-folder"),
    pytest.param("Kong", 'echo "x > docs/design/x.md', True, 2, id="kong-unclosed-design"),
    pytest.param("Kong", "cat <<E <<F\necho 'a\nE\nF\ntouch docs/design/x.md\necho 'b\n", True, 2, id="kong-heredoc-doubt-quote-design"),
    pytest.param("Kong", 'cat <<E <<F\necho "a\nE\nF\nrm docs/adr/0001.md\necho "b\n', True, 2, id="kong-heredoc-doubt-dquote-adr"),
    pytest.param("Kong", 'echo "x > /tmp/z', True, 2, id="kong-unclosed-outside"),
    pytest.param("Kong", "rm -rf $UNSET_X/docs/design", False, 0, id="kong-rm-unresolved-no-workshop"),
    pytest.param("Kong", "mv docs/design/x.md /tmp/elsewhere.md", True, 2, id="kong-mv-source"),
    pytest.param("Kong", "rm docs/*/x.md", True, 2, id="kong-rm-glob"),
    pytest.param("Kong", "git -C docs rm design/x.md", True, 2, id="kong-git-c-rm"),
    pytest.param("Kong", "bash -c 'rm -rf docs'", True, 2, id="kong-bash-rm-docs"),
    pytest.param("Kong", "ls docs/design", True, 0, id="kong-ls-design"),
    pytest.param("Kong", "touch /tmp/x", True, 0, id="kong-touch-outside"),
    pytest.param("Kong", "echo x > docs/design/x.md", True, 2, id="kong-redirect-design"),
    pytest.param("Kong", "echo x >> docs/adr/0001.md", True, 2, id="kong-append-adr"),
    pytest.param("Kong", "echo x | tee docs/design/x.md", True, 2, id="kong-tee-design"),
    pytest.param("Kong", "cp /tmp/a docs/design/x.md", True, 2, id="kong-cp-destination"),
    pytest.param("Kong", 'cp f "~/docs/design/x.md"', ["~/docs/design/x.md"], 2, id="kong-cp-quoted-tilde-workshop"),
    pytest.param("Kong", "mv f '~/docs/design/x.md'", ["~/docs/design/x.md"], 2, id="kong-mv-quoted-tilde-workshop"),
    pytest.param("Kong", "cp f ~/docs/design/x.md", ["~/docs/design/x.md"], 0, id="kong-cp-unquoted-tilde-home"),
    pytest.param("Kong", 'rm -f "~/docs/design/x.md"', ["~/docs/design/x.md"], 2, id="kong-rm-quoted-tilde-workshop"),
    pytest.param("Kong", "echo x > '~/docs/design/x.md'", ["~/docs/design/x.md"], 2,
                 id="kong-redirect-quoted-tilde-workshop"),
    pytest.param("Kong", 'git rm "~/docs/design/x.md"', ["~/docs/design/x.md"], 2, id="kong-git-rm-quoted-tilde-workshop"),
    pytest.param("Kong", "ln -s /tmp/a docs/design/x.md", True, 2, id="kong-ln-destination"),
    pytest.param("Kong", "truncate -s0 docs/design/x.md", True, 2, id="kong-truncate-design"),
    pytest.param("Kong", "sed -i s/a/b/ docs/design/x.md", True, 2, id="kong-sed-inplace"),
    pytest.param("Kong", "perl -i -pe 1 docs/design/x.md", True, 2, id="kong-perl-inplace"),
    pytest.param("Kong", "mv /tmp/a docs/design/x.md", True, 2, id="kong-mv-destination"),
    pytest.param("Kong", "touch docs/design/x.md", True, 2, id="kong-touch-design"),
    pytest.param("Kong", "echo x > $UNSET_X/docs/design/x.md", True, 2, id="kong-redirect-unresolved"),
    pytest.param("Nagatha", "echo x > docs/design/x.md", True, 2, id="nagatha-redirect-design"),
    pytest.param("Kong", "echo x > /tmp/x", True, 0, id="kong-redirect-outside"),
    pytest.param("Kong", "cp docs/design/x.md /tmp/y", True, 0, id="kong-cp-source"),
    pytest.param("Kong", "sed -n p docs/design/x.md", True, 0, id="kong-sed-read"),
    pytest.param("Designer-Dan", "echo x > docs/design/x.md", True, 0, id="designer-redirect-design"),
    pytest.param("Kong", "echo x > docs/design/x.md", False, 0, id="kong-redirect-no-workshop"),
    pytest.param("Kong", "rm build/out", True, 0, id="kong-rm-outside"),
    pytest.param("Nagatha", "rm docs/design/x.md", True, 2, id="nagatha-rm-design"),
    pytest.param("Designer-Dan", "rm docs/design/x.md", True, 0, id="designer-rm-design"),
    pytest.param("Kong", "rm -rf docs", False, 0, id="kong-rm-no-workshop"),
    pytest.param("Kong", "patch -p1 <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", False, 2, id="kong-heredoc-non-request"),
    pytest.param("Kong", 'echo "x > docs/design/x.md', ["docs/*.md"], 2, id="kong-unclosed-glob-design"),
    pytest.param("Kong", 'rm -rf docs "x', ["docs/*.md"], 2, id="kong-unclosed-glob-docs"),
    pytest.param("Kong", 'echo "x > /tmp/z', ["docs/*.md"], 2, id="kong-unclosed-glob-outside"),
    pytest.param("Kong", 'echo "x > notes/a.md', ["*.md"], 2, id="kong-unclosed-glob-basename"),
    ]
] + [
    pytest.param("Kong", "echo x > docs/design/x.md", True, 2, "absent", id="kong-landing-root-absent"),
    pytest.param("Kong", "echo x > docs/design/x.md", True, 2, "empty", id="kong-landing-root-empty"),
])
def test_pretool_workshop_staff(run_hook, tmp_path, session, command, workshop, expected, root):
    home = tmp_path.resolve() / "home"
    team = home / "devlop/team-example"
    repo = team / ("workcrews/Widget/repo-Widget" if root == "set" else "wo/Widget/plain-dir")
    (repo / "docs/design").mkdir(parents=True)
    (repo / "docs/adr").mkdir()
    (repo / "docs/design/x.md").touch()
    (repo / "docs/adr/0001.md").touch()
    if workshop == ["~/docs/design/x.md"]:
        (repo / "~/docs/design").mkdir(parents=True)
        (repo / "~/docs/design/x.md").touch()
    (team / "team").mkdir()
    (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "."}}}))
    manifest = team / ("team.toml" if root == "set" else "example.toml")
    manifest.write_text(
        ('product = "widget"\n' if root != "set" else "")
        + (f"worktree_root = {json.dumps(str(team))}\n" if root == "set"
           else 'worktree_root = ""\n' if root == "empty" else "")
        + f"repo = {json.dumps(str(repo))}\n"
        'orchestrator_owns = ["docs"]\n'
        + (f'workshop_files = {json.dumps(workshop)}\n' if isinstance(workshop, list)
           else 'workshop_files = ["docs/design/", "docs/adr/"]\n' if workshop else "")
        + '[[lanes]]\nname = "Widget"\npath = "."\n'
        '[[assistants]]\nname = "Designer-Dan"\nrole = "designer"\nagent = "repo-designer"\n'
        '[[assistants]]\nname = "Kong"\nagent = "spec-guard"\n'
        '[[assistants]]\nname = "Nagatha"\nagent = "integration-builder"\n'
        '[[assistants]]\nname = "Docs-Dan"\nagent = "docs"\n'
    )
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON", "HERDR_"))}
    (home / "outside").mkdir()
    (home / "outside/fix.diff").write_text(
        "--- a/docs/design/x.md\n+++ b/docs/design/x.md\n@@ -1 +1 @@\n-old\n+new\n"
    )
    env.pop("UNSET_X", None)
    env.update({"HOME": str(home), "TMPDIR": str(home / "outside"),
                env_name('CODETEAM_HOME'): str(home / "devlop/codeteam"),
                env_name('CODETEAM_MANIFEST'): str(manifest), env_name('CODETEAM_SESSION'): session})
    if root == "set":
        (repo / ".git").mkdir()
    if "{team}" in command:
        lane = team / "wo/Widget"
        lane.mkdir(parents=True)
        (lane / "stray.sh").touch()
        command = command.replace("{team}", shlex.quote(str(team)))
    if "{plain}" in command or "{plain_empty}" in command:
        plain = team / "wo/Widget/plain-dir"
        plain.mkdir(parents=True)
        (plain / "notes.txt").touch()
        if "{plain}" in command:
            (plain / "docs/design").mkdir(parents=True)
            (plain / "docs/design/x.md").touch()
        command = command.replace("{plain}", shlex.quote(str(plain)))
        command = command.replace("{plain_empty}", shlex.quote(str(plain)))
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, cwd=repo)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == expected
    if expected == 2:
        if command.startswith("rsync --log-file="):
            assert "docs/design/x.md" in result.stderr
        assert "designer" in result.stderr.lower()
        if workshop == ["~/docs/design/x.md"]:
            assert str(repo / "~/docs/design/x.md") in result.stderr
        assert len(result.stderr.splitlines()) == 1
    else:
        assert result.stderr == ""
