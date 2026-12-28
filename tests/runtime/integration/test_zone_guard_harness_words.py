# codechi:test rit
import pytest

from zone_guard_harness_fixtures import built, guard_decision, harness  # noqa: F401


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
    pytest.param("sed -I '' 's/x$//' {R}/f", "deny", id="sed-bsd-capital-i-target-harness"),
    pytest.param("gsed -i 's/x$//' {R}/f", "deny", id="gsed-target-harness"),
    pytest.param("perl -pi -e 's/a$//' {R}/f", "deny", id="perl-target-harness"),
    pytest.param("sed -Ei 's/a/b/' {R}/f", "deny", id="sed-cluster-target-harness"),
    pytest.param("eval \"sed -I '' 's/x/y/' {R}/f\"", "deny", id="eval-sed-bsd-capital-i-harness"),
    pytest.param("eval \"gsed -i 's/x/y/' {R}/f\"", "deny", id="eval-gsed-harness"),
    pytest.param("eval \"sed -Ei 's/x/y/' {R}/f\"", "deny", id="eval-sed-cluster-harness"),
    pytest.param("eval \"sed -ni 's/x/y/' {R}/f\"", "deny", id="eval-sed-n-cluster-harness"),
    pytest.param("eval \"sed -l 5 -i 's/x/y/' {R}/f\"", "deny", id="eval-sed-line-length-harness"),
    pytest.param("eval \"sed -Ei 's/x/y/' {S}/f\"", "allow", id="eval-sed-cluster-outside"),
    pytest.param("perl -pi.bak -e 's/a/b/' {R}/f", "deny", id="perl-suffix-target-harness"),
    pytest.param("for f in {S}/a {R}/b; do rm $f; done", "deny", id="loop-target-harness"),
    pytest.param("for f in $(ls {S}); do rm $f; done", "deny", id="loop-unknown-values"),
    pytest.param("echo rm $NOPE_UNSET_VAR > {R}/f", "deny", id="echo-redirect-harness"),
    pytest.param("echo $(rm {R}/x)", "deny", id="echo-substitution-harness"),
    pytest.param("echo 'rm {R}/x' | sh", "deny", id="echo-piped-write-harness"),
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
def test_harness_non_target_words(run_hook, harness, command, expected):
    assert guard_decision(run_hook, harness, command) == expected


@pytest.mark.parametrize("command,link,expected", [
    pytest.param("touch '{{a,b}}/f'", True, "deny", id="quoted-brace-link-harness"),
    pytest.param(r"touch \{{a,b\}}/f", True, "deny", id="escaped-brace-link-harness"),
    pytest.param("touch '{{a,b}}/f'", False, "allow", id="quoted-brace-real-directory"),
])
def test_harness_literal_brace_directory(run_hook, harness, command, link, expected):
    paths, _ = harness
    (paths["O"] / "a").mkdir()
    (paths["O"] / "b").mkdir()
    literal = paths["O"] / "{a,b}"
    if link:
        literal.symlink_to(paths["R"], target_is_directory=True)
    else:
        literal.mkdir()
    assert guard_decision(run_hook, harness, command) == expected
