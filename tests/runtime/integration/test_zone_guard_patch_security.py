# codechi:test zit
from dan.paths.env_name import env_name
import json
import os
from pathlib import Path
import shlex
import subprocess

import pytest

from dan.program.hooks import LocalPorts
from zone_guard_outside_root_fixtures import outside_root_command


@pytest.mark.parametrize("seat,command,refused", [
    pytest.param("tilde", 'patch -d "~/x" -p0 < {d}', "BKit/app/~/x", id="quoted-double-tilde-directory"),
    pytest.param("tilde", "patch -d '~/x' -p0 < {d}", "BKit/app/~/x", id="quoted-single-tilde-directory"),
    pytest.param("tilde", r"patch -d \~/x -p0 < {d}", "BKit/app/~/x", id="escaped-tilde-directory"),
    pytest.param("tilde", 'patch -p0 -i "~/x/f" {af}', "BKit/app/~/x", id="quoted-tilde-input"),
    pytest.param("tilde", "patch -d ~/x -p0 < {d}", None, id="unquoted-tilde-directory"),
    pytest.param("tilde", 'rm -f "~/x/f"', "BKit/app/~/x", id="quoted-tilde-rm"),
    pytest.param("tilde", 'git add "~/x"', "git add on `~/x`", id="git-add-quoted-tilde"),
    pytest.param("lane", 'git -C ../../BKit/app add "~/x"', "git add on `~/x`", id="git-c-add-quoted-tilde"),
    pytest.param("tilde", 'git rm "~/x"', "git rm on `~/x`", id="git-rm-quoted-tilde"),
    pytest.param("tilde", 'git mv "~/x" {d}', "git mv on `~/x`", id="git-mv-quoted-tilde"),
    pytest.param("lane", 'git add "~/x"', None, id="git-add-quoted-tilde-inside"),
    pytest.param("lane", 'git -C "$UNSET_X" add "~/x"', "~/x", id="git-add-quoted-tilde-unknown-folder"),
    pytest.param("git-repo", "git checkout ':(top)packages/kits/BKit/app/gone'",
                 "git checkout on `:(top)packages/kits/BKit/app/gone`", id="magic-checkout-top-outside"),
    pytest.param("lane", "git rm ':(glob)../../BKit/app/*'", "git rm on `:(glob)../../BKit/app/*`",
                 id="magic-rm-glob-outside"),
    pytest.param("lane", "git rm ':(glob)../../BK*/app/~/x/f'", "git rm on `:(glob)../../BK*/app/~/x/f`",
                 id="magic-glob-match-outside"),
    pytest.param("lane", "git -C ../../BKit/app rm ':(literal)f'", "git rm on `:(literal)f`",
                 id="magic-rm-literal-outside"),
    pytest.param("git-repo", "git restore ':/packages/kits/BKit/app/gone'",
                 "git restore on `:/packages/kits/BKit/app/gone`", id="magic-restore-short-top-outside"),
    pytest.param("lane", "git mv ':(literal)../../BKit/app/f' d", "git mv on `:(literal)../../BKit/app/f`",
                 id="magic-mv-literal-outside"),
    pytest.param("lane", "git -C ../../BKit/app add ':(literal)f'", "git add on `:(literal)f`",
                 id="magic-add-literal-outside"),
    pytest.param("lane", "git -C ../../BKit/app rm -- -A", "git rm on `-A`", id="git-rm-dash-a-after-separator"),
    pytest.param("lane", "git add ':(glob)*.py'", None, id="magic-add-glob-inside"),
    pytest.param("lane", "git rm ':(literal)f'", None, id="magic-rm-literal-inside"),
    pytest.param("lane", "git add . ':!vendor'", None, id="magic-add-exclude-inside"),
    pytest.param("lane", "git rm -r . ':^x'", None, id="magic-rm-exclude-inside"),
    pytest.param("lane", "git -C \"$UNSET_X\" add ':(top)f'",
                 "cannot tell which folder", id="magic-add-unknown-folder"),
    pytest.param("lane", "git restore ../../BKit/app/f", "../../BKit/app/f", id="git-restore-outside-walls"),
    pytest.param("lane", "git checkout -- ../../BKit/app/f", "../../BKit/app/f", id="git-checkout-path-outside-walls"),
    pytest.param("lane", "git checkout branch-not-a-file", None, id="git-checkout-branch-allowed"),
    pytest.param("git-repo", "git checkout ../../BKit/app/gone", "../../BKit/app/gone", id="git-checkout-deleted-tracked"),
    pytest.param("git-repo", "git -C ../../BKit/app checkout release-branch", None, id="git-checkout-real-branch-outside"),
    pytest.param("git-repo", "git -C ../../BKit/app checkout not-a-revision", "not-a-revision", id="git-checkout-nonrevision-outside"),
    pytest.param("git-repo", "git -C ../../BKit/app checkout HEAD gone", "`gone`", id="git-checkout-later-word-is-path"),
    pytest.param("git-repo", 'git -C "$UNSET_X" checkout release-branch', "`release-branch`",
                 id="git-checkout-revision-unknown-folder"),
    pytest.param("git-repo", "git -C ../../BKit/app restore :/", "`:/`", id="git-restore-worktree-root-outside"),
    pytest.param("git-repo", "git -C ../../BKit/app add :/", None, id="git-add-worktree-root-allowed"),
    pytest.param("git-repo", "git -C ../../../.. add .", None, id="git-add-own-root-allowed"),
    pytest.param("outside-root", 'git -C "{outside_root}" add .', "git add on `.`",
                 id="git-add-outside-claude-worktree-root"),
    pytest.param("outside-root", 'git -C "{newline_root}" add .', "git add on `.`",
                 id="git-add-outside-claude-worktree-root-newline"),
    pytest.param("outside-root", 'git -C "{outside_root}" add packages', "git add on `packages`",
                 id="git-add-outside-claude-worktree-root-packages"),
    pytest.param("outside-root", 'git -C "{no_git_root}" add .', "git add on `.`",
                 id="git-add-outside-claude-worktree-root-no-git"),
    pytest.param("lane", 'git -C "$UNSET_X" add f', "`f`", id="git-add-relative-unknown-folder"),
    pytest.param("lane", 'git -C "$UNSET_X" rm f', "`f`", id="git-rm-relative-unknown-folder"),
    pytest.param("lane", 'git -C "$UNSET_X" restore f', "`f`", id="git-restore-relative-unknown-folder"),
    pytest.param("lane", 'git -C "$UNSET_X" add {af}', None, id="git-add-absolute-unknown-folder-inside"),
    pytest.param("lane", "git -C ../../BKit/app restore .", "`.`", id="git-restore-dot-outside"),
    pytest.param("lane", "git -C ../../BKit/app rm -r .", "`.`", id="git-rm-dot-outside"),
    pytest.param("lane", "git -C ../../BKit/app mv . {af}", "`.`", id="git-mv-dot-outside"),
    pytest.param("lane", "git -C ../../BKit/app checkout -- .", "`.`", id="git-checkout-dot-outside"),
    pytest.param("lane", "git -C ../../BKit/app add .", "`.`", id="git-add-dot-outside"),
    pytest.param("lane", "git restore ../..", "../..", id="git-restore-ancestor"),
    pytest.param("lane", "git add ../..", None, id="git-add-ancestor-allowed"),
    pytest.param("lane", "git add .", None, id="git-add-dot-inside"),
    pytest.param("tilde", "env -S 'rm -f ~/x/f'", "BKit/app/~/x", id="env-split-tilde-rm"),
    pytest.param("tilde", "env -S 'patch -d ~/x -p0' < {d}", "BKit/app/~/x", id="env-split-tilde-patch"),
    pytest.param("tilde", "rm -f ~/x/f", None, id="unquoted-tilde-rm"),
    pytest.param("tilde", 'rm -f "./~/x/f"', "BKit/app/~/x", id="dot-tilde-rm"),
    pytest.param("tilde", 'rm -f "~/x/f*"', "BKit/app/~/x", id="quoted-tilde-glob"),
    pytest.param("lane", 'rm -f "~/x/f*"', "matches no file", id="quoted-tilde-glob-unmatched"),
    pytest.param("tilde", "rm -f [~]/x/f*", "BKit/app/~/x", id="bracket-tilde-glob"),
    pytest.param("tilde", 'mv "~/x/f*" {d}', "BKit/app/~/x", id="quoted-tilde-glob-mv-source"),
    pytest.param("tilde", 'cp {d} "~/x/{{a,b}}"', "BKit/app/~/x", id="quoted-tilde-brace-cp"),
    pytest.param("tilde", 'cp {d} --target-directory="~/x"', "BKit/app/~/x", id="quoted-tilde-long-target-cp"),
    pytest.param("tilde", 'cp {d} -t"~/x"', "BKit/app/~/x", id="quoted-tilde-short-target-cp"),
    pytest.param("lane", "patch -p$N -i {d}", "strip count", id="strip-dollar"),
    pytest.param("lane", "patch -p`true` -i {d}", "strip count", id="strip-backtick"),
    pytest.param("staff", "patch -p$N -i {d}", "strip count", id="staff-strip-dollar"),
    pytest.param("lane", "exec 0< {e}; patch README.md", "cannot read the diff", id="file-inherited-stdin"),
    pytest.param("lane", "patch -e -i {d} f", "ed script", id="ed-short"),
    pytest.param("lane", "patch --ed -i {d} f", "ed script", id="ed-long"),
    pytest.param("lane", "parallel 'patch -e -i {d} f' ::: x", "ed script", id="ed-nested-runner"),
    pytest.param("lane", '{{ echo "$(git apply -p0 -)"; }} < {d}', "cannot read the diff", id="nested-apply-stdin"),
    pytest.param("staff", '{{ echo "$(git apply -p0)"; }} < {d}', "cannot read the diff", id="staff-nested-apply-stdin"),
    pytest.param("lane", "git am -p0 < {x}", "BKit/app/f", id="am-stdin-outside"),
    pytest.param("lane", "git am -p0 {x}", "BKit/app/f", id="am-file-outside"),
    pytest.param("lane", '{{ echo "$(git am -p0)"; }} < {d}', "cannot read the diff", id="nested-am-stdin"),
    pytest.param("staff", '{{ echo "$(git am -p0)"; }} < {d}', "cannot read the diff", id="staff-nested-am-stdin"),
    pytest.param("lane", "git am --continue", None, id="am-continue"),
    pytest.param("lane", 'echo "$(git apply -p0 < {d})"', "cannot read the diff", id="nested-apply-own-redirect"),
    pytest.param("lane", "git apply -p0 < {d}", None, id="top-level-apply-stdin"),
    pytest.param("staff", "patch '/abs/$X' -i {d}", "holding `$` or a backtick", id="staff-absolute-dollar-file"),
    pytest.param("staff", "patch '../$X' -i {d}", "holding `$` or a backtick", id="staff-climbing-dollar-file"),
    pytest.param("staff", "patch -o '/abs/`x`' -i {d} f", "holding `$` or a backtick", id="staff-absolute-backtick-output"),
    pytest.param("staff", "patch -o '../`x`' -i {d} f", "holding `$` or a backtick", id="staff-climbing-backtick-output"),
    pytest.param("lane", "./cat {d} | patch -p0", "patch reading a pipe", id="relative-cat-pipe"),
    pytest.param("lane", "PATH=./bin cat {d} | patch -p0", "patch reading a pipe", id="path-cat-pipe"),
    pytest.param("lane", "cat {d} | patch -p0", None, id="bare-cat-pipe"),
    pytest.param("lane", "/bin/cat {d} | patch -p0", None, id="bin-cat-pipe"),
    pytest.param("lane", "cat {d} | sh -c 'exec 0< {e}; patch -p0'", "patch reading a pipe", id="pipe-sh-exec-stdin"),
    pytest.param("lane", "cat {d} | bash -c 'patch -p0'", "patch reading a pipe", id="pipe-bash"),
    pytest.param("lane", "cat {d} | eval 'patch -p0'", "patch reading a pipe", id="pipe-eval"),
    pytest.param("lane", "cat {d} | coproc patch -p0", "patch reading a pipe", id="pipe-coproc"),
    pytest.param("lane", "cat {d} | exec patch -p0", "patch reading a pipe", id="pipe-exec"),
    pytest.param("lane", "{{ while true; do patch -p0; done < {e}; }} < {d}", "BKit/app/f", id="loop-closer-stdin"),
    pytest.param("lane", "{{ echo done < {e}; patch -p0; }} < {d}", None, id="done-argument-not-closer"),
    pytest.param("lane", "setsid patch -d ~/devlop/team-x/workcrews/AKit/repo-AKit/packages/kits/BKit/app -p0 < {d}", "BKit/app", id="review-setsid-tilde"),
    pytest.param("tilde", '''sh -c 'patch -d ~"/x" -p0 < {d}' ''', "BKit/app/~", id="review-sh-partial-tilde"),
    pytest.param("lane", "{{ exec 0< {e}; patch -p0; }} < {d}", "BKit/app/f", id="review-group-exec-stdin"),
    pytest.param("lane", "sh -c 'exec 0< {e}; patch -p0' < {d}", "BKit/app/f", id="review-sh-exec-stdin"),
    pytest.param("lane", "cat {d} | {{ exec 0< {e}; patch -p0; }}", "patch reading a pipe", id="review-pipe-group-exec-stdin"),
    pytest.param("lane", '''cat {d} | env -S 'sh -c "exec 0< {e}; patch -p0"' ''', "patch reading a pipe", id="review-pipe-env-s"),
    pytest.param("lane", "cat {d} | sudo -s 'exec 0< {e}; patch -p0'", "patch reading a pipe", id="review-pipe-sudo-s"),
    pytest.param("lane", "PATH=./bin; cat {d} | patch -p0", "patch reading a pipe", id="review-path-before-pipe"),
    pytest.param("lane", "export PATH=./bin; cat {d} | patch -p0", "patch reading a pipe", id="review-export-path-before-pipe"),
    pytest.param("lane", "cat() {{ true; }}; cat {d} | patch -p0", "patch reading a pipe", id="review-cat-function-before-pipe"),
    pytest.param("lane", "cat {d} | coproc NAME {{ patch -p0; }}", "patch reading a pipe", id="review-pipe-coproc-group"),
    pytest.param("lane", "{{ if true; then patch -p0; fi < {e}; }} < {d}", "BKit/app/f", id="review-fi-stdin"),
    pytest.param("lane", "{{ case x in x) patch -p0;; esac < {e}; }} < {d}", "BKit/app/f", id="review-esac-stdin"),
    pytest.param("lane", "{{ if true; then while true; do patch -p0; done < {e}; fi; }} < {d}", "BKit/app/f", id="review-nested-done-stdin"),
    pytest.param("tilde", "awk 'BEGIN {{ print 1 > \"~/x/f\" }}'", "BKit/app/~/x", id="sev1-awk-literal-tilde"),
    pytest.param("lane", "cp {d} --t=../../BKit/app", "BKit/app", id="sev1-cp-target-t-equals"),
    pytest.param("lane", "cp {d} --target=../../BKit/app", "BKit/app", id="sev1-cp-target-equals"),
    pytest.param("lane", "cp {d} --target ../../BKit/app", "BKit/app", id="sev1-cp-target-separated"),
    pytest.param("tilde", 'cp {d} --targ="~/x"', "BKit/app/~/x", id="sev1-cp-target-quoted-tilde"),
    pytest.param("lane", 'echo "$(patch -p0)" < {d}', "cannot read the diff", id="sev1-patch-substitution-holder-stdin"),
    pytest.param("lane", 'cat {d} | echo "$(patch -p0)" < {d}', "cannot read the diff", id="sev1-patch-substitution-pipe-holder-stdin"),
    pytest.param("lane", 'cat {d} | echo "a\nb $(patch -p0)"', None, id="held-stdin-quoted-newline-allowed"),
    pytest.param("lane", 'cat {e} | echo "a\nb $(patch -p0)"', "BKit/app/f", id="held-stdin-quoted-newline-outside"),
    pytest.param("lane", 'echo "$(patch -p0 < {d})"', None, id="sev1-patch-substitution-own-stdin"),
    pytest.param("lane", 'cd "~/x" && touch f', "the folder `~/x`", id="sev1-cd-double-quoted-tilde"),
    pytest.param("lane", "cd '~/x' && touch f", "the folder `~/x`", id="sev1-cd-single-quoted-tilde"),
    pytest.param("lane", 'git -C "~/x" rm f', "the folder `~/x`", id="git-c-lane-double-quoted-tilde"),
    pytest.param("lane", "git -C '~/x' rm f", "the folder `~/x`", id="git-c-lane-single-quoted-tilde"),
    pytest.param("tilde", 'git -C "~/x" rm f', "the folder `~/x`", id="git-c-tilde-double-quoted-tilde"),
    pytest.param("lane", "git -C ~/x status", None, id="git-c-lane-unquoted-tilde"),
    pytest.param("staff-workshop", 'git -C "~/x" rm f', "~/x/f",
                 id="git-c-staff-workshop-double-quoted-tilde"),
    pytest.param("staff-workshop", 'git -C "~/x" add f', "~/x/f",
                 id="git-c-staff-workshop-add-double-quoted-tilde"),
    pytest.param("staff-workshop", "git -C ~+ rm f", "cannot resolve 'f' to rule out workshop files",
                 id="git-c-staff-workshop-dir-stack"),
])
def test_patch_security(guard, run_hook, monkeypatch, seat, command, refused):
    monkeypatch.delenv("UNSET_X", raising=False)
    a, b = guard.a, guard.b
    root = a.parents[3]
    if seat == "git-repo":
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        (b / "gone").write_text("tracked\n")
        subprocess.run(["git", "-C", str(root), "add", "packages/kits/BKit/app/gone"], check=True)
        subprocess.run(["git", "-C", str(root), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                        "commit", "-q", "-m", "base"], check=True)
        subprocess.run(["git", "-C", str(root), "branch", "release-branch"], check=True)
        subprocess.run(["git", "-C", str(root), "branch", "gone"], check=True)
        (b / "gone").unlink()
        (b / "release-branch").mkdir()
    inside = "--- f\n+++ f\n@@ -1 +1 @@\n-old\n+new\n"
    (a / "d").write_text(inside)
    (a / "e").write_text("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n@@ -1 +1 @@\n-old\n+new\n")
    (a / "x").write_text("From sender@example.invalid Mon Sep 17 00:00:00 2001\nSubject: patch\n\n" + (a / "e").read_text())
    (guard.home / "x").mkdir()
    absolute = f"--- {a}/f\n+++ {a}/f\n@@ -1 +1 @@\n-old\n+new\n"
    (guard.home / "x" / "f").write_text(absolute)
    (b / "~" / "x").mkdir(parents=True)
    (b / "~" / "x" / "f").write_text(absolute)
    if seat == "outside-root":
        command = outside_root_command(guard, command)
    paths = {"d": a / "d", "e": a / "e", "x": a / "x", "af": a / "f"}
    command = command.format(**{k: shlex.quote(str(v)) for k, v in paths.items()})
    if seat in ("staff", "staff-workshop"):
        manifest = guard.home / "devlop/team-x/team.toml"
        if seat == "staff-workshop":
            (guard.outside / "w" / ".git").mkdir()
            (guard.outside / "w" / "~" / "x").mkdir(parents=True)
        manifest.write_text(('workshop_files = ["~/"]\n' if seat == "staff-workshop" else "")
                            + '[[assistants]]\nname = "Kong"\nagent = "spec-guard"\n')
        env = dict(os.environ, **{env_name('CODETEAM_SESSION'): "Kong"}, **{env_name('CODETEAM_MANIFEST'): str(manifest)})
        env.pop(env_name('CODETEAM_ZONE'), None)
        env.pop(env_name('CODETEAM_SWT'), None)
        payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(guard.outside / "w")}
        result = run_hook(Path("zone-guard.py"), ("pretool",), input=json.dumps(payload), env=env, cwd=guard.outside / "w")
        result = result.stderr if result.returncode else None
    elif seat == "git-repo":
        def configure(ctx):
            ports = LocalPorts(dict(os.environ))
            ctx.ports.guarded = ports.guarded
            ctx.ports.git = ports.git

        payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(a)}
        result = run_hook(Path("zone-guard.py"), ("pretool",), input=json.dumps(payload), env=dict(os.environ), cwd=a,
                          configure=configure)
        result = result.stderr if result.returncode else None
    else:
        result = guard.decide("Bash", {"command": command}, str(b if seat == "tilde" else a))
    if refused is None:
        assert result is None
    else:
        assert result is not None
        assert refused in result
        if refused == "`release-branch`":
            assert "cannot tell which folder" in result
        elif refused == "strip count":
            assert "use a literal strip count" in result
        elif refused == "ed script":
            assert "write the change with Edit" in result
        elif refused == "holding `$` or a backtick":
            assert "write the path out with no $ or backtick" in result
