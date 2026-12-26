# codechi:test zit
import json
from pathlib import Path
import shlex

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("session,tool,path,command,kind,docs,expected,workshop", [
    pytest.param("Widget", "Edit", "docs/reference/SPEC.md", "", "request", "", 2, False, id="lane-edit-spec"),
    pytest.param("Widget", "Write", "zone/docs/INTERFACE.md", "", "request", "", 2, False, id="lane-write-interface"),
    pytest.param("Widget", "Bash", "zone/docs/INTERFACE.md", "tee", "request", "", 2, False, id="lane-tee-interface"),
    pytest.param("Widget", "Bash", "docs/reference/SPEC.md", "git-add", "request", "", 2, False, id="lane-git-add-spec"),
    pytest.param("Widget", "Bash", "docs/reference/SPEC.md", "git checkout HEAD -- docs/reference/SPEC.md", "request", "", 2, False, id="lane-checkout-spec"),
    pytest.param("Widget", "Bash", "zone/docs/INTERFACE.md", "git restore --source HEAD~1 zone/docs/INTERFACE.md", "request", "", 2, False, id="lane-restore-interface"),
    pytest.param("Widget", "Bash", "SPEC.md", "git restore --source HEAD~1 -- SPEC.md", "request", "", 2, False, id="lane-restore-root-spec"),
    pytest.param("Widget", "Bash", "zone/docs", "rm -r zone/docs", "request", "", 2, False, id="lane-rm-docs-dir"),
    pytest.param("Widget", "Bash", "docs/reference", "rm -r docs/reference", "request", "", 2, False, id="lane-rm-spec-folder"),
    pytest.param("Docs", "Bash", "docs/reference", "rm -r docs/reference", "request", "Docs", 0, False, id="docs-rm-spec-folder"),
    pytest.param("Widget", "Bash", "notes", "rm -r notes", "request", "", 2, False, id="lane-rm-lower-interface-folder"),
    pytest.param("Widget", "Bash", "drafts", "rm -r drafts", "request", "", 2, False, id="lane-rm-lower-spec-folder"),
    pytest.param("Docs", "Bash", "notes", "rm -r notes", "request", "Docs", 2, False, id="docs-rm-lower-interface-folder"),
    pytest.param("Docs", "Bash", "drafts", "rm -r drafts", "request", "Docs", 0, False, id="docs-rm-lower-spec-folder"),
    pytest.param("Widget", "Bash", "notes", "git rm -r notes", "request", "", 2, False, id="lane-git-rm-lower-interface-folder"),
    pytest.param("Widget", "Bash", "tools", "rm -r tools", "request", "", 0, False, id="lane-rm-lower-spec-underscore-folder"),
    pytest.param("Widget", "Bash", "holder", "rm -r holder", "request", "", 0, False, id="lane-rm-folder-holding-only-specs-subfolder"),
    pytest.param("Widget", "Bash", "longs", "rm -r longs", "request", "", 2, False, id="lane-rm-long-s-spec-folder"),
    pytest.param("Docs", "Bash", "zone/docs/INTERFACE.md", "git restore --source HEAD~1 zone/docs/INTERFACE.md", "request", "Docs", 2, False, id="docs-restore-interface"),
    pytest.param("Docs", "Bash", "zone/docs", "rm -r zone/docs", "request", "Docs", 2, False, id="docs-rm-docs-dir"),
    pytest.param("Docs", "Bash", "zone/docs/INTERFACE.md", "tee", "request", "Docs", 2, False, id="rework-docs-tee-interface"),
    pytest.param("Docs", "Bash", "INTERFACE.md", 'cd "~/x" && echo x > INTERFACE.md', "request", "Docs", 2, False, id="docs-unknown-quoted-tilde-interface"),
    pytest.param("Docs", "Bash", "INTERFACE.md", 'cd "$X" && echo x > INTERFACE.md', "request", "Docs", 2, False, id="docs-unknown-variable-interface"),
    pytest.param("Docs", "Bash", "SPEC.md", 'cd "$X" && echo x > SPEC.md', "request", "Docs", 0, False, id="docs-unknown-variable-spec"),
    pytest.param("Docs", "Bash", "interface.md", 'cd "$X" && echo x > interface.md', "request", "Docs", 2, False, id="docs-unknown-variable-lower-interface"),
    pytest.param("Docs", "Bash", "Interface.MD", 'cd "$X" && echo x > Interface.MD', "request", "Docs", 2, False, id="docs-unknown-variable-mixed-interface"),
    pytest.param("Docs", "Bash", "interfaces.md", 'cd "$X" && echo x > interfaces.md', "request", "Docs", 2, False, id="docs-unknown-variable-plural-interface"),
    pytest.param("Docs", "Bash", "notes.txt", 'cd "$X" && echo x > notes.txt', "request", "Docs", 0, False, id="docs-unknown-variable-notes"),
    pytest.param("Docs", "Bash", "INTERFACE.md", "echo x > $X/INTERFACE.md", "request", "Docs", 2, False, id="docs-known-variable-interface"),
    pytest.param("Docs", "Bash", "INTERFACE.md", "echo x > {a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}INTERFACE.md", "request", "Docs", 2, False, id="docs-known-brace-overflow-interface"),
    pytest.param("Docs", "Bash", "interface.md", "echo x > {a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}interface.md", "request", "Docs", 2, False, id="docs-known-brace-overflow-lower-interface"),
    pytest.param("Docs", "Bash", "INTERFACE.md", 'cd "$X" && cp /tmp/INTERFACE.md .', "request", "Docs", 2, False, id="docs-unknown-cp-interface"),
    pytest.param("Docs", "Bash", "SPEC.md", 'cd "$X" && cp /tmp/SPEC.md .', "request", "Docs", 0, False, id="docs-unknown-cp-spec"),
    pytest.param("Docs", "Bash", "zone/docs/SPEC.md", "cp /tmp/SPEC.md zone/docs/SPEC.md", "request", "Docs", 0, False, id="docs-known-cp-spec"),
    pytest.param("Docs", "Bash", "README.md", "echo x > {a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}README.md", "request", "Docs", 0, False, id="docs-known-brace-overflow-readme"),
    pytest.param("Docs", "Bash", "zone/docs/INTERFACE.md", "echo x > zone/docs/$UNSET_N", "request", "Docs", 2, False, id="docs-known-redirect-unset-name"),
    pytest.param("Docs", "Bash", "zone/docs/INTERFACE.md", "cp /tmp/SPEC.md zone/docs/$UNSET_N", "request", "Docs", 2, False, id="docs-known-cp-unset-name"),
    pytest.param("Docs", "Bash", "INTERFACE.md", 'cd "$X" && cp {src}/INTER*.md .', "request", "Docs", 2, False, id="docs-unknown-cp-interface-glob"),
    pytest.param("Docs", "Bash", "INTERFACE.md", 'cd "$X" && cp /tmp/$UNSET_N .', "request", "Docs", 2, False, id="docs-unknown-cp-unset-name"),
    pytest.param("Docs", "Bash", "INTERFACE.md", 'cd "$X" && cp /tmp/{I,}NTERFACE.md .', "request", "Docs", 2, False, id="docs-unknown-cp-brace-interface"),
    pytest.param("Docs", "Bash", "zone/docs/INTERFACE.md", "cd zone/docs && cp {src}/INTER*.md .", "request", "Docs", 2, False, id="docs-known-cp-interface-glob"),
    pytest.param("Docs", "Bash", "zone/docs/SPEC.md", "cd zone/docs && cp {src}/S*.md .", "request", "Docs", 0, False, id="docs-known-cp-spec-glob"),
    pytest.param("Docs", "Bash", "zone/docs/nomatch*", "cp /tmp/INTERFACE.md zone/docs/nomatch*", "request", "Docs", 0, False, id="docs-known-cp-unmatched-destination-glob"),
    pytest.param("Docs", "Bash", "zone/docs/INTERFACE*", "cp /tmp/INTERFACE.md zone/docs/INTERFACE*", "request", "Docs", 2, False, id="docs-known-cp-protected-destination-glob"),
    pytest.param("Docs", "Bash", "zone/docs/INTERFACE*", "echo x > zone/docs/INTERFACE*", "request", "Docs", 2, False, id="docs-known-redirect-protected-glob"),
    pytest.param("Docs", "Bash", "INTERFACE.md", 'cd "$X" && cp INTER*.md .', "request", "Docs", 2, False, id="docs-unknown-cp-relative-interface-glob"),
    pytest.param("Docs", "Bash", "zone/docs/INTERFACE.md", "patch -p1 -i {interface_diff}", "request", "Docs", 2, False, id="r3-docs-patch-interface"),
    pytest.param("Docs", "Bash", "zone/docs/SPEC.md", "patch -p1 -i {spec_diff}", "request", "Docs", 0, False, id="r3-docs-patch-spec"),
    pytest.param("Kong", "Bash", "zone/docs/SPEC.md", "patch zone/docs/SPEC.md /tmp/nonexistent-staff-workshop.diff", "request", "Docs", 2, False, id="r3-kong-patch-spec-no-workshop"),
    pytest.param("Kong", "Bash", "zone/docs/SPEC.md", 'echo "x > zone/docs/SPEC.md', "request", "", 2, False, id="rework-kong-unclosed-spec"),
    pytest.param("Designer-Dan", "Bash", "zone/docs/INTERFACE.md", "git restore --source HEAD~1 zone/docs/INTERFACE.md", "request", "", 0, False, id="designer-restore-interface"),
    pytest.param("Designer-Dan", "Bash", "zone/docs", "rm -r zone/docs", "request", "", 0, False, id="designer-rm-docs-dir"),
    pytest.param("Widget", "Bash", "zone/docs/x.py", "git restore zone/docs/x.py", "request", "", 0, False, id="lane-restore-code"),
    pytest.param("Widget", "Edit", "README.md", "", "request", "", 0, False, id="lane-readme"),
    pytest.param("Widget", "Edit", "scripts/interface_check.py", "", "request", "", 0, False, id="lane-edit-interface-code"),
    pytest.param("Widget", "Edit", "docs/reference/SPEC.md", "", "zone", "", 0, False, id="zone-folder-spec"),
    pytest.param("Designer-Dan", "Edit", "docs/reference/SPEC.md", "", "request", "", 0, False, id="designer-spec"),
    pytest.param("Docs", "Edit", "docs/reference/SPEC.md", "", "request", "Docs", 0, False, id="docs-spec"),
    pytest.param("Docs", "Write", "zone/docs/interface.md", "", "request", "Docs", 2, False, id="docs-write-lower-interface"),
    pytest.param("Docs", "Edit", "docs/reference/SPEC.md", "", "request", "role-only", 2, False, id="docs-name-not-identity"),
    pytest.param("Scribe", "Edit", "docs/reference/SPEC.md", "", "request", "Scribe", 0, False, id="scribe-spec"),
    pytest.param("Widget", "Edit", "docs/reference/SPEC.md", "", "request", "none", 2, False, id="no-docs-entry"),
    pytest.param("Kong", "Edit", "docs/reference/SPEC.md", "", "request", "", 2, False, id="non-lane-spec"),
    pytest.param("Kong", "Bash", "docs/reference/SPEC.md", "echo x > docs/reference/SPEC.md", "request", "", 2, False, id="kong-redirect-spec"),
    pytest.param("Docs", "Edit", "docs/design/SPEC-x.md", "", "request", "Docs", 0, True, id="docs-workshop"),
    pytest.param("Widget", "Edit", "docs/design/SPEC-x.md", "", "request", "Docs", 2, True, id="lane-workshop"),
    pytest.param("Docs", "Edit", "docs/reference/SPEC.md", "", "request", "uppercase", 0, False, id="docs-agent-case"),
    pytest.param("Kong", "Bash", "README.md", "patch -p1 <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "request", "", 2, False, id="kong-heredoc-no-workshop"),
    pytest.param("Kong", "Bash", "README.md", "patch -p1 <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "request", "", 2, True, id="kong-heredoc-workshop"),
    pytest.param("Docs", "Bash", "README.md", "patch -p1 <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "request", "Docs", 2, False, id="docs-heredoc"),
    pytest.param("Docs", "Bash", "README.md", "patch -p1 <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "request", "Docs", 2, True, id="docs-heredoc-workshop"),
    pytest.param("Kong", "Bash", "README.md", "git apply <<< 'diff'", "request", "", 2, False, id="kong-herestring-git-apply"),
    pytest.param("Kong", "Bash", "README.md", "patch -p1 -i <(cat {diff})", "request", "", 2, False, id="kong-process-patch"),
    pytest.param("Kong", "Bash", "README.md", "printf '%s\\n' diff | patch -p1", "request", "", 2, False, id="kong-pipe-patch-no-workshop"),
    pytest.param("Kong", "Bash", "README.md", "patch -d $UNSET_X -p1 -i {diff}", "request", "", 2, False, id="kong-unknown-folder-patch"),
    pytest.param("Kong", "Bash", "README.md", "git apply $UNSET_X/fix.diff", "request", "", 2, False, id="kong-dollar-name-git-apply"),
    pytest.param("Kong", "Bash", "README.md", "git -C $UNSET_X apply {diff}", "request", "", 2, False, id="kong-git-c-unknown"),
    pytest.param("Docs", "Bash", "README.md", "git apply <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "request", "Docs", 2, False, id="docs-heredoc-git-apply"),
    pytest.param("Designer-Dan", "Bash", "README.md", "patch -p1 <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "request", "", 0, False, id="designer-heredoc"),
    pytest.param("Kong", "Bash", "README.md", "patch -p1 -i {diff}", "request", "", 0, False, id="kong-readable-diff"),
    pytest.param("Kong", "Bash", "README.md", "cd $UNSET_X && patch -p1 -i {diff}", "request", "", 2, False, id="kong-cd-unknown-patch"),
    pytest.param("Kong", "Bash", "README.md", "cd $UNSET_X && git apply {diff}", "request", "", 2, False, id="kong-cd-unknown-git-apply"),
    pytest.param("Docs", "Bash", "README.md", "cd $UNSET_X && patch -p1 <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "request", "Docs", 2, True, id="docs-cd-unknown-heredoc"),
    pytest.param("Docs", "Bash", "zone/docs/SPEC.md", "patch -p1 -i /tmp/nonexistent-staff-workshop.diff", "request", "Docs", 2, False, id="docs-missing-diff"),
    pytest.param("Widget", "Bash", "zone/docs/INTERFACE.md", "patch -p1 <<'EOF'\n--- a/zone/docs/INTERFACE.md\n+++ b/zone/docs/INTERFACE.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "request", "", 2, True, id="lane-heredoc-interface"),
    pytest.param("Widget", "Bash", "zone/docs/INTERFACE.md", "git apply <<'EOF'\n--- a/zone/docs/INTERFACE.md\n+++ b/zone/docs/INTERFACE.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "request", "", 2, True, id="lane-heredoc-git-apply-interface"),
    pytest.param("Widget", "Bash", "README.md", "patch -p1 -i {diff}", "request", "", 0, False, id="lane-readable-diff"),
    pytest.param("Kong", "Bash", "README.md", "patch -d {folder} -p1 <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="kong-outside-patch-request-heredoc"),
    pytest.param("Kong", "Bash", "README.md", "git -C {folder} apply <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="kong-outside-git-request-heredoc"),
    pytest.param("Kong", "Bash", "README.md", "patch -d $UNSET_X -p1 <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="kong-outside-unknown-heredoc"),
    pytest.param("Widget", "Bash", "README.md", "patch -d {folder} -p1 <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="lane-outside-patch-request-heredoc"),
    pytest.param("Kong", "Bash", "README.md", "patch -p1 <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, True, id="kong-outside-heredoc-workshop"),
    pytest.param("Kong", "Bash", "README.md", "patch -p1 <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "zone", "", 2, True, id="kong-zone-heredoc-workshop"),
    pytest.param("orc", "Bash", "README.md", "patch -d $UNSET_X -p1 <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="orc-outside-unknown-heredoc"),
    pytest.param("Kong", "Bash", "README.md", "patch -d {outside} -d ~/devlop/team-example/wo/Widget/request-one -p1 <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="item1-patch-second-tilde-directory"),
    pytest.param("Kong", "Bash", "README.md", "git --work-tree {folder} apply <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="item2-git-work-tree"),
    pytest.param("Kong", "Bash", "README.md", "git --git-dir={folder}/.git apply <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="item2-git-dir-equals"),
    pytest.param("Kong", "Bash", "README.md", "git -c core.worktree={folder} apply <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="item2-git-config-worktree"),
    pytest.param("Kong", "Bash", "README.md", "GIT_WORK_TREE={folder} git apply <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="item2-env-work-tree"),
    pytest.param("Kong", "Bash", "README.md", "GIT_DIR={folder}/.git git apply <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="item2-env-git-dir"),
    pytest.param("Kong", "Bash", "README.md", "git apply --dir={folder} <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="item2-apply-dir-abbreviation"),
    pytest.param("Kong", "Bash", "README.md", 'git -C "`echo {folder}`" apply {diff}', "outside", "", 2, False, id="item2-git-c-backtick-readable-diff"),
    pytest.param("Kong", "Bash", "README.md", "git apply --d={folder} <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="item2-apply-d-equals"),
    pytest.param("Kong", "Bash", "README.md", "git apply --d {folder} <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="item2-apply-d-value"),
    pytest.param("Kong", "Bash", "README.md", "patch -d {folder_glob} -p1 <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="item2-patch-d-glob"),
    pytest.param("Kong", "Bash", "README.md", "git -C {folder_glob} apply <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="item2-git-c-glob"),
    pytest.param("Kong", "Bash", "README.md", "git apply --directory={folder_glob} {diff}", "outside", "", 2, False, id="item2-apply-directory-glob-readable"),
    pytest.param("Kong", "Bash", "zone/docs/INTERFACE.md", "GIT_WORK_TREE={folder} git apply {interface_diff}", "outside", "", 2, False, id="item2-env-work-tree-readable"),
    pytest.param("Kong", "Bash", "README.md", "patch -d ~- -p1 <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="item1-patch-d-oldpwd"),
    pytest.param("Kong", "Bash", "README.md", "git -C ~+ apply <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="item1-git-c-pwd"),
    pytest.param("Kong", "Bash", "README.md", "patch -d ~1 -p1 <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="item1-patch-d-dirstack"),
    pytest.param("Kong", "Bash", "README.md", "git --work-tree=$UNSET_X apply {diff}", "outside", "", 2, False, id="item2-work-tree-unknown-readable"),
    pytest.param("Kong", "Bash", "zone/docs/INTERFACE.md", "git apply --directory=~/devlop/team-example/wo/Widget/request-one {interface_diff}", "outside", "", 0, False, id="item2-apply-directory-glued-tilde"),
    pytest.param("Kong", "Bash", "zone/docs/INTERFACE.md", "git --namespace --git-dir={folder} --work-tree={folder} apply {interface_diff}", "outside", "", 2, False, id="item2-namespace-swallows-git-dir"),    pytest.param("Kong", "Bash", "zone/docs/INTERFACE.md", "patch --directory=~/devlop/team-example/wo/Widget/request-one -p1 -i {interface_diff}", "outside", "", 0, False, id="item1-patch-directory-glued-tilde"),
    pytest.param("Kong", "Bash", "README.md", "patch -d {main} -p1 <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, True, id="item3-main-repository-outside-team"),
    pytest.param("Kong", "Bash", "README.md", "patch -d {sandbox} -p1 <<'EOF'\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, True, id="item3-sandbox-repository-inside-team"),
    pytest.param("Kong", "Bash", "README.md", "printf '%s\\n' diff | patch -d {outside} -p1", "outside", "", 2, True, id="item4-outside-patch-pipe"),
    pytest.param("Kong", "Bash", "README.md", "patch -d {outside} -p1 -i <(cat {diff})", "outside", "", 2, True, id="item4-outside-patch-process-substitution"),
    pytest.param("Kong", "Bash", "README.md", "printf '%s\\n' diff | git apply", "outside", "", 2, True, id="item4-outside-git-apply-pipe"),
    pytest.param("Widget", "Bash", "README.md", "patch -p1 <<'EOF'\n--- /tmp/x/README.md\n+++ /tmp/x/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="lane-outside-absolute-patch-heredoc"),
    pytest.param("Widget", "Bash", "README.md", "git apply <<'EOF'\n--- /tmp/x/README.md\n+++ /tmp/x/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="lane-outside-absolute-git-heredoc"),
    pytest.param("Widget", "Bash", "README.md", "cat /tmp/nonexistent-staff-workshop.diff | patch -p1", "outside", "", 2, False, id="lane-outside-missing-cat-patch-pipe"),
    pytest.param("Kong", "Bash", "README.md", "patch -p1 <<'EOF'\n--- /tmp/x/README.md\n+++ /tmp/x/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="kong-outside-absolute-patch-heredoc"),
    pytest.param("Kong", "Bash", "README.md", "git apply <<'EOF'\n--- /tmp/x/README.md\n+++ /tmp/x/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="kong-outside-absolute-git-heredoc"),
    pytest.param("Kong", "Bash", "README.md", "cat /tmp/nonexistent-staff-workshop.diff | patch -p1", "outside", "", 2, False, id="kong-outside-missing-cat-patch-pipe"),
    pytest.param("orc", "Bash", "README.md", "patch -p1 <<'EOF'\n--- /tmp/x/README.md\n+++ /tmp/x/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="orc-outside-absolute-patch-heredoc"),
    pytest.param("orc", "Bash", "README.md", "git apply <<'EOF'\n--- /tmp/x/README.md\n+++ /tmp/x/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="orc-outside-absolute-git-heredoc"),
    pytest.param("orc", "Bash", "README.md", "cat /tmp/nonexistent-staff-workshop.diff | patch -p1", "outside", "", 2, False, id="orc-outside-missing-cat-patch-pipe"),
    pytest.param("Docs", "Bash", "README.md", "patch -p1 <<'EOF'\n--- /tmp/x/README.md\n+++ /tmp/x/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "Docs", 2, False, id="docs-outside-absolute-patch-heredoc"),
    pytest.param("Docs", "Bash", "README.md", "git apply <<'EOF'\n--- /tmp/x/README.md\n+++ /tmp/x/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "Docs", 2, False, id="docs-outside-absolute-git-heredoc"),
    pytest.param("Docs", "Bash", "README.md", "cat /tmp/nonexistent-staff-workshop.diff | patch -p1", "outside", "Docs", 2, False, id="docs-outside-missing-cat-patch-pipe"),
    pytest.param("Kong", "Bash", "README.md", "patch -p1 <<'EOF'\n--- /tmp/x/README.md\n+++ /tmp/x/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "zone", "", 2, False, id="kong-zone-no-workshop-patch-heredoc"),
    pytest.param("Designer-Dan", "Bash", "README.md", "patch -p1 <<'EOF'\n--- /tmp/x/README.md\n+++ /tmp/x/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 0, False, id="designer-outside-patch-heredoc"),
    pytest.param("Kong", "Bash", "README.md", "patch -p1 -i $UNSET_X", "outside", "", 2, False, id="kong-outside-dollar-diff"),
    pytest.param("Kong", "Bash", "README.md", "git apply -p $UNSET_X <<'EOF'\n--- /tmp/x/README.md\n+++ /tmp/x/README.md\n@@ -1 +1 @@\n-base\n+new\nEOF", "outside", "", 2, False, id="kong-outside-git-apply-dollar-strip-heredoc"),
])
def test_pretool_docs_files(run_hook, docs_team, tmp_path, session, tool, path, command, kind, docs, expected, workshop):
    home, team, repo, folder, sandbox, env = docs_team(tmp_path, session, kind, docs, workshop)
    env.pop("X", None)
    env.pop("UNSET_N", None)
    if path in {"notes", "drafts", "tools", "longs"}:
        (folder / path).mkdir()
        (folder / path / {"notes": "interface.md", "drafts": "spec.md", "tools": "spec_notes.py",
                        "longs": "\u017fpec.md"}[path]).write_text("base\n")
    if path == "holder":
        (folder / "holder" / "specs").mkdir(parents=True)
    (home / "src").mkdir()
    for name in ("INTERFACE.md", "SPEC.md"):
        (home / "src" / name).write_text("base\n")
    original_command = command
    command = command.replace("{diff}", shlex.quote(str(home / "outside/fix.diff")))
    command = command.replace("{spec_diff}", shlex.quote(str(home / "outside/spec.diff")))
    command = command.replace("{interface_diff}", shlex.quote(str(home / "outside/interface.diff")))
    command = command.replace("{folder}", shlex.quote(str(folder)))
    command = command.replace("{folder_glob}", str(folder)[:-1] + "?")
    command = command.replace("{main}", shlex.quote(str(repo)))
    command = command.replace("{sandbox}", shlex.quote(str(sandbox)))
    command = command.replace("{outside}", shlex.quote(str(home / "outside")))
    command = command.replace("{src}", shlex.quote(str(home / "src")))
    target = folder / path
    if command == "git-add":
        target.write_text("changed\n")
        tool_input = {"command": f"git add {shlex.quote(path)}"}
    elif command == "tee":
        tool_input = {"command": f"tee {shlex.quote(str(target))}"}
    elif tool == "Bash":
        tool_input = {"command": command}
    else:
        tool_input = {"file_path": str(target)}
    cwd = home / "outside" if kind == "outside" else folder
    payload = {"tool_name": tool, "tool_input": tool_input, "cwd": str(cwd)}
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, cwd=cwd)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == expected
    if expected == 0:
        assert result.stderr == ""
    else:
        if tool != "Bash" or command in ("git-add", "tee"):
            assert (path if command == "git-add" else str(target)) in result.stderr
        if session == "Docs" and original_command in (
            'cd "~/x" && echo x > INTERFACE.md',
            'cd "$X" && echo x > INTERFACE.md',
            "echo x > $X/INTERFACE.md",
            "echo x > {a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}INTERFACE.md",
            "echo x > {a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}interface.md",
            'cd "$X" && cp /tmp/INTERFACE.md .',
            'cd "$X" && echo x > interface.md',
            'cd "$X" && echo x > Interface.MD',
            'cd "$X" && echo x > interfaces.md',
            "echo x > zone/docs/$UNSET_N",
            "cp /tmp/SPEC.md zone/docs/$UNSET_N",
            'cd "$X" && cp {src}/INTER*.md .',
            'cd "$X" && cp /tmp/$UNSET_N .',
            'cd "$X" && cp /tmp/{I,}NTERFACE.md .',
            'cd "$X" && cp INTER*.md .',
        ):
            assert "cannot resolve" in result.stderr
        if original_command == "cd zone/docs && cp {src}/INTER*.md .":
            assert "is a protected request file" in result.stderr
        if "{interface_diff}" in original_command:
            assert "INTERFACE.md" in result.stderr
            assert "cannot read the diff" not in result.stderr
        if any(word in original_command for word in ("{folder_glob}", " ~- ", " ~+ ", " ~1 ", "--work-tree=$UNSET_X")):
            assert "unknown folder" in result.stderr
            assert "run it from a literal folder" in result.stderr
        elif "git apply -p $UNSET_X" in command:
            assert "a strip count the guard cannot know" in result.stderr
            assert "use a literal strip count" in result.stderr
        elif ("<<'EOF'" in command and "$UNSET_X" not in command) or "<<<" in command or command.startswith("cat /tmp/nonexistent"):
            assert "cannot read the diff" in result.stderr
        elif command == "patch -p1 -i $UNSET_X":
            assert "cannot judge `$UNSET_X`" in result.stderr
        unread = "cannot read the diff" in result.stderr
        assert ("only the designer is exempt from diff inspection" in result.stderr) == unread
        assert len(result.stderr.splitlines()) == 1
