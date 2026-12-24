# codechi:test rit
"""Wrapper and dynamic-command checks through the real pretool hook."""
import json
import os
from pathlib import Path
import shlex
from types import SimpleNamespace

import pytest

from test_zone_guard_run_hook import run_hook


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.fixture(scope="module")
def scratch(tmp_path_factory):
    """The team tree and its git repo, built once for the module; `guard` puts back what a case changes."""
    base = tmp_path_factory.mktemp("ref-wrappers")
    home = base / "home"
    team = home / "devlop/team-example"
    repo = team / "workcrews/Widget/repo"
    inside = repo / "packages/Widget"
    inside.mkdir(parents=True)
    (inside / "tracked").touch()
    (repo / "outside").mkdir()
    (repo / "outside/tracked").touch()
    (repo / "f").touch()
    (team / "team").mkdir()
    lanes = team / "team/team.json"
    lanes.write_text(json.dumps({"lanes": {"Widget": {"path": "packages/Widget"}}}))
    manifest = team / "team.toml"
    manifest.write_text('orchestrator_owns = ["outside"]\n')
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(home), "CODETEAM_HOME": str(home / "devlop/codeteam"),
                "CODETEAM_MANIFEST": str(manifest), "CODETEAM_SESSION": "Widget",
                "CODETEAM_ZONE": "packages/Widget", "CODETEAM_SWT": str(repo)})
    (repo / ".git").mkdir()
    (repo / ".git/config").touch()
    return SimpleNamespace(home=home, team=team, repo=repo, inside=inside, manifest=manifest, env=env,
                           saved={lanes: lanes.read_bytes(), manifest: manifest.read_bytes()})


@pytest.fixture
def guard(scratch):
    # The hook writes only its audit log; run() changes the env, team.json and team.toml. Remove the log, rewrite the
    # two files from their saved bytes, and give each case a fresh copy of the env.
    (scratch.home / ".claude/audit/hook-events.log").unlink(missing_ok=True)
    for path, data in scratch.saved.items():
        path.write_bytes(data)
    home, team, repo, inside, manifest = scratch.home, scratch.team, scratch.repo, scratch.inside, scratch.manifest
    env = dict(scratch.env)

    def run(command, refused, token, unwalled=False, packages_only=False):
        if unwalled or packages_only:
            env["CODETEAM_ZONE"] = "."
            (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "."}}}))
        if packages_only:
            manifest.write_text("")
        command = command.replace("{inside}", shlex.quote(str(inside))).replace(
            "{outside}", shlex.quote(str(repo / "outside")))
        if token:
            token = token.replace("{repo}", str(repo))
        payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}
        result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env)
        log = home / ".claude/audit/hook-events.log"
        assert not log.exists() or "error_fail_open" not in log.read_text()
        assert result.returncode == (2 if refused else 0), result.stderr
        if refused:
            assert "Zone guard:" in result.stderr
            assert token in result.stderr
        else:
            assert result.stderr == ""
    return run


@pytest.mark.parametrize("command,refused,token", [
    pytest.param('python3 -c "import sys,re;t=open(sys.argv[1]).read();print(len(t))" packages/Widget/transcript.jsonl', False, None, id="a-python-c-argv"),
    pytest.param("python3 -c 'import sys; print(sys.argv[1])' x", False, None, id="a-python-c-single"),
    pytest.param("perl -e 'print $ARGV[0]' x", False, None, id="a-perl-e"),
    pytest.param("node -e 'console.log(process.argv[1])' x", False, None, id="a-node-e"),
    pytest.param('codeteam2 say M general X NOTE Y "refused: python3 -c \'import sys; print(sys.argv[1])\' x"', False, None, id="a-say-quotes-python-c"),
    pytest.param(r'''/Users/bob/devlop/team-dan/design/dan/v2/bin/codeteam2 say /Users/bob/devlop/team-dan2x/team/manifest/dan-2x.toml general Coord-buildq ANSWER Orc-Dan2x "Two ordinary in-walls refusals (#5894). (1) python3 -c \"import sys,re;t=open(sys.argv[1]).read();...\" <transcript.jsonl> (a read-only scan of my own transcript) -> 'Zone guard: the command word \`sys.argv[1]\` is rewritten by the shell, so the guard cannot tell what it runs; name the program' (the brackets are inside a quoted -c string, not a command word). (2) a read-only for-loop over git diff --name-only with case \"\$f\" in */validation/*) ... esac -> 'Zone guard: the command word \`*/validation/*\` is rewritten by the shell, so the guard cannot tell what it runs; name the program' (a case pattern is not a command word). Exact text of (2)'s full command was not kept; the refusal line is verbatim."''', False, None, id="c-say-escaped-quotes-hash"),
    pytest.param(r"""cd {inside} && /Users/bob/devlop/team-dan/design/dan/bin/codeteam say /Users/bob/devlop/team-dan2x/team/manifest/dan-2x.toml general runtime NOTE Orc-Dan2x "Guard evidence for 5899, from runtime's coordinator today. Command (read-only, inside the walls): cd /Users/bob/devlop/team-dan2x/zwt/runtime && for r in develop-2.x zone/land zone/loop; do git grep -l -e docs_land -e docs-land \$r -- lib bin v2; done, followed by a second git grep. Refusal: PreToolUse:Bash hook error: Rule 6: one plain command per shell call; use the Grep and Glob tools for searches. The Grep and Glob tools are not available in this session (No such tool available: Grep), so the hint points nowhere, and a read-only loop over refs is ordinary work."; printf '%s\n' '- Orc #5899 (Bob guardrails, ADR 2033): send exact command and refusal for ordinary work the guard refuses. Sent one: the Rule 6 refusal of a read-only git grep loop, whose hint names a Grep tool this session does not have.' >> handoff.md""", False, None, id="d-say-apostrophe-escaped-dollar"),
    pytest.param('codeteam2 say M hooks hooks NOTE Orc-Dan2x "the guard refuses, on a listed read, the git environment variables ...: GIT_CONFIG*, GIT_TRACE*, ..."', False, None, id="e2-say-git-env-globs"),
    pytest.param("bash -c 'rm {outside}/tracked'", True, "{repo}/outside/tracked", id="n-bash-c-judged"),
    pytest.param("eval 'rm {outside}/tracked'", True, "{repo}/outside/tracked", id="n-eval-judged"),
    pytest.param('echo "x $(rm {outside}/tracked) y"', True, "{repo}/outside/tracked", id="n-dollar-paren-judged"),
    pytest.param("python3 -c 'pass' 'git branch -D zone/x'", True, "zone/x", id="n-python-c-other-argument"),
    pytest.param('zone-tool grant /Users/bob/devlop/team-codeteam-jj/wo/loop/restart-when-safe \'.\' --reason "rerun after join exit-3 rebase: rebase brought runtime\'s bin/land_v55/session change (render_roles, plan_check), which v2 loads; whole zone and its integration group must run on the rebased tree"', False, None, id="grant-reason-apostrophe"),
    pytest.param('zone-tool grant /Users/bob/devlop/team-codeteam-jj/wo/loop/restart-when-safe \'one . owns=v2/[!ct]*:v2/teams:v2/tools:v2/codeteam2/[!d]*:v2/tests/conftest.py:v2/tests/integration/test_jj_loop_real.py:v2/tests/integration/test_launch_task_list.py:v2/tests/integration/test_loop.py:v2/tests/integration/test_patrol_queue_refusals_findings.py:v2/tests/integration/test_status_*:v2/tests/integration/test_statuscount.py:v2/tests/integration/test_switch_on.py:v2/tests/integration/test_wake_run_launch.py:v2/tests/test_agent_check_action.py:v2/tests/test_allowed_agents.py:v2/tests/test_backup_*:v2/tests/test_bounce_waits.py:v2/tests/test_check_agents.py:v2/tests/test_clear_wake.py:v2/tests/test_cmd_*:v2/tests/test_confirm_exit_sleep.py:v2/tests/test_disk_watch.py:v2/tests/test_exit_dialog_seen.py:v2/tests/test_for_creator.py:v2/tests/test_herdr.py:v2/tests/test_initial_agents.py:v2/tests/test_lane_lines.py:v2/tests/test_launch_agent.py:v2/tests/test_milestones_list_id.py:v2/tests/test_open_work_order_leads.py:v2/tests/test_other_team.py:v2/tests/test_own_*:v2/tests/test_patrol_*:v2/tests/test_queue_refusals.py:v2/tests/test_refresh.py:v2/tests/test_resume_cancelled.py:v2/tests/test_say.py:v2/tests/test_say_unknown.py:v2/tests/test_session_agent_file.py:v2/tests/test_sleep.py:v2/tests/test_squash_held.py:v2/tests/test_staff_*:v2/tests/test_stalled.py:v2/tests/test_stalled_waits.py:v2/tests/test_start_*:v2/tests/test_starving_lane.py:v2/tests/test_status_*:v2/tests/test_task_*:v2/tests/test_team_idle.py:v2/tests/test_tick_stagger.py:v2/tests/test_turn_since_start.py:v2/tests/test_up_start.py:v2/tests/test_v2.py:v2/tests/test_waiting_reviews.py:v2/tests/test_wake_run.py:v2/tests/test_work_order_records.py:v2/tests/test_scheduler_*:v2/tests/test_herdr_*:v2/tests/test_screen_*:v2/tests/test_store_*:v2/tests/test_transport_*:v2/tests/test_plugin_*:v2/tests/test_team_[!m]*:v2/tests/test_team_merge_* env:CODETEAM_KINDS_BY_NAME=1\' --reason "rerun after join exit-3 rebase: it brought the runtime change to bin/land_v55/session which v2 loads; the whole unit run must run on the rebased tree (the earlier grant on key . did not match)"', False, None, id="grant-owns-key"),
    pytest.param('/Users/bob/devlop/team-codeteam-jj/design/codeteam-jj/v2/bin/codeteam2 say /Users/bob/devlop/team-codeteam-jj/design/codeteam-jj/teams/codeteam-jj.toml loop loop NOTE Orc-Codeteam-jj "Process, for team codeteam: zone-tool counts whole runs in a work order folder under a key holding the lane\'s full owns list, e.g. \'one . owns=v2/[!ct]*:...:v2/tests/test_team_merge_* env:CODETEAM_KINDS_BY_NAME=1\' (guard_run.py:74-83). The REFUSED text tells the coordinator to run zone-tool grant <wt> \'<that key>\', but the zone guard refuses that command line (\'the command word RUNNER_INPUT is rewritten by the shell\'). A grant on \'.\' is accepted and logged, yet matches nothing (restart-when-safe, 22:11), so the lead was refused again. I granted through a scratch script that reads the key from the guard file. Cost: one wasted lead round. Fix wanted: grant takes the DIR (and group) and builds the key itself, or the guard lets the printed command through."', False, None, id="say-note-quoted-key"),
    pytest.param('codeteam-land M squash zonetool -m "x (y)"', False, None, id="quoted-parens-land"),
    pytest.param('codeteam2 say M general X NOTE Y "a (b)"', False, None, id="quoted-parens-say"),
    pytest.param('codeteam2 say M general X NOTE Y "a it\'s"', False, None, id="quoted-parens-apostrophe"),
    pytest.param("awk 'length > 120 {print FILENAME\": \"FNR}' f", False, None, id="awk-length-brace"),
    pytest.param("awk '{ print $1 }' f", False, None, id="awk-spaced-brace"),
    pytest.param("awk '{ print > \"packages/Widget/out\" }' f", False, None, id="awk-write-inside"),
    pytest.param('codeteam2 say M hooks hooks NOTE Orc-Codeteam-jj "Please have the zone tree\'s sparse set widened; I squash strip-prefix-up when zit is green"', False, None, id="say-apostrophe-semicolon"),
    pytest.param('codeteam2 say M hooks hooks NOTE Orc-Codeteam-jj "the lane\'s report #18292"', False, None, id="say-hash-apostrophe"),
    pytest.param('codeteam2 say M hooks hooks NOTE Orc-Codeteam-jj "json\'s # key"', False, None, id="say-hash-apostrophe-spaced"),
    pytest.param("parallel 'git branch -D zone/x # it'\"'\"'s' ::: a", True, "zone/x", id="hash-comment-cuts"),
    pytest.param("parallel 'git status # x\ngit branch -D zone/x\necho \"open' ::: a", True, "could not read", id="hash-comment-newline-open"),
    pytest.param("parallel 'git status # a\\b\ngit branch -D zone/x' ::: a", True, "zone/x", id="hash-comment-backslash"),
    pytest.param("awk '{ print $1 > \"outside/x\" }' f", True, "{repo}/outside/x", id="awk-write-outside"),
    pytest.param("awk 'length > 120 {print FILENAME > \"outside/x\"}' f", True, "{repo}/outside/x", id="awk-compare-write-outside"),
    pytest.param("awk '{ system(\"rm outside/tracked\") }' f", True, "{repo}/outside/tracked", id="awk-system-outside"),
    pytest.param("awk -v x=1 'BEGIN { system(\"rm outside/tracked\") }'", True, "{repo}/outside/tracked", id="awk-option-system"),
    pytest.param("awk --assign x=1 'BEGIN { system(\"rm outside/tracked\") }'", True, "{repo}/outside/tracked", id="awk-long-option-system"),
    pytest.param("awk -W 'source=BEGIN { system(\"rm outside/tracked\") }'", True, "{repo}/outside/tracked", id="awk-w-source-system"),
    pytest.param("awk --sou='BEGIN { system(\"rm outside/tracked\") }'", True, "{repo}/outside/tracked", id="awk-abbrev-source-system"),
    pytest.param(r'''awk '{ system("\147it branch -D zone/x") }' f''', True, r"\147it", id="awk-octal-system"),
    pytest.param(r'''awk 'BEGIN { print > "packages/Widget/\056\056/x" }' f''', True, r"\056", id="awk-octal-write"),
    pytest.param("awk -W 'BEGIN { system(\"rm outside/tracked\") }' f", True, "{repo}/outside/tracked", id="awk-bwk-w"),
    pytest.param("awk -E 'BEGIN { system(\"rm outside/tracked\") }' f", True, "{repo}/outside/tracked", id="awk-bwk-e-file"),
    pytest.param("awk --source='x' 'BEGIN { system(\"rm outside/tracked\") }' f", True, "{repo}/outside/tracked", id="awk-bwk-source"),
    pytest.param("gawk -i inplace '{ print }' outside/tracked", True, "awk `-i`", id="awk-include-inplace"),
    pytest.param("awk --lo lib.awk '{ print }' f", True, "awk `--lo`", id="awk-long-prefix-load"),
    pytest.param("awk '@load \"rwarray\"; BEGIN { writea(\"outside/x\", a) }' f", True, "awk `@load`", id="awk-load-directive"),
    pytest.param("awk '{ print }' node_modules/@types/x", False, None, id="awk-at-file-operand"),
    pytest.param("awk '{ system($0) }' f", True, "system($0)", id="awk-system-dynamic"),
    pytest.param("awk '{ print > $2 }' f", True, "$2", id="awk-write-dynamic"),
    pytest.param("awk '{ print | \"sh\" }' f", True, "$SHELL_STDIN", id="awk-pipe-shell"),
    pytest.param('codeteam2 say M hooks hooks NOTE Orc-Codeteam-jj "Please have the zone tree\'s sparse set widened', True, "could not read", id="say-unclosed-apostrophe"),
    pytest.param('codeteam-land $(echo M) squash zonetool -m "x (y)"', False, None, id="quoted-parens-substitution"),
    pytest.param('codeteam2 say M general Coord-hooks NOTE Orc-Codeteam-jj "Please check this question for the team. Is a lane\'s workcrews folder allowed to hold the work from another lane?"', False, None, id="quoted-parens-coord"),
    pytest.param("parallel '{ git branch -D zone/x; }' ::: a", True, "$RUNNER_INPUT", id="quoted-parens-brace-group"),
    pytest.param("parallel '{ git branch -D zone/x }' ::: a", True, "$RUNNER_INPUT", id="quoted-parens-brace-group-open"),
    pytest.param("parallel '{a;git branch -D zone/x}' ::: a", True, "$RUNNER_INPUT", id="quoted-parens-brace-separator"),
    pytest.param("parallel '{a $(git branch -D zone/x)}' ::: a", True, "$RUNNER_INPUT", id="quoted-parens-brace-substitution"),
    pytest.param("parallel '{a `git branch -D zone/x`}' ::: a", True, "$RUNNER_INPUT", id="quoted-parens-brace-backtick"),
    pytest.param("parallel '{} branch -D zone/b' ::: git", True, "$RUNNER_INPUT", id="placeholder-git-branch"),
    pytest.param("echo x | parallel '{} branch -D zone/b'", True, "$RUNNER_INPUT", id="placeholder-stdin-branch"),
    pytest.param("echo 'git branch -D zone/x' | parallel 'awk \"BEGIN{system(\\\"{}\\\")}\" f'", True, "$RUNNER_INPUT", id="awk-refeed-system"),
    pytest.param("parallel '{} push origin :zone/b' ::: git", True, "$RUNNER_INPUT", id="placeholder-git-push"),
    pytest.param("parallel '{} update-ref -d refs/heads/zone/b' ::: git", True, "$RUNNER_INPUT", id="placeholder-git-update-ref"),
    pytest.param("parallel '{} status' ::: git", True, "$RUNNER_INPUT", id="placeholder-git-status"),
    pytest.param("parallel '{} --version' ::: python3", True, "$RUNNER_INPUT", id="placeholder-options-only"),
    pytest.param("parallel '{} -D' ::: 'git branch zone/x'", True, "$RUNNER_INPUT", id="placeholder-options-from-input"),
    pytest.param("parallel '$({} -d {})' ::: 'git branch zone/x'", True, "$RUNNER_INPUT", id="placeholder-substitution-template"),
    pytest.param("parallel '{} -D zone/b' ::: 'git branch'", True, "$RUNNER_INPUT", id="placeholder-multiword-branch"),
    pytest.param("parallel '{} origin :zone/b' ::: 'git push'", True, "$RUNNER_INPUT", id="placeholder-multiword-push"),
    pytest.param("parallel 'git branch -D zone/x\necho \"a' ::: a", True, "zone/x", id="quoted-parens-newline-unclosed"),
    pytest.param("parallel 'git branch -D zone/x; echo \"a' ::: a", False, None, id="quoted-parens-semicolon-unclosed"),
    pytest.param(r"""parallel '$'"'"'a\'"'"'b'"'"'; git branch -D zone/x' ::: a""", True, "could not read", id="quoted-parens-parallel-ansi"),
    pytest.param(r"""parallel '$(echo $'"'"'a\'"'"'b'"'"'; git branch -D zone/x)' ::: a""", True, "could not read", id="quoted-parens-parallel-substitution-ansi"),
    pytest.param("parallel 'unknownrunner $G update-ref refs/heads/zone/x HEAD' ::: a", True, "refs/heads/zone/x", id="zrb3-k1-parallel-runner-variable"),
    pytest.param("parallel 'unknownrunner git update-ref refs/heads/zone/x HEAD' ::: a", True, "refs/heads/zone/x", id="zrb3-k1-parallel-runner-git"),
    pytest.param("parallel 'unknownrunner $(which git) update-ref refs/heads/zone/x HEAD' ::: a", True, "refs/heads/zone/x", id="zrb3-k1-parallel-runner-substitution"),
    pytest.param("parallel 'unknownrunner foo bar' ::: a", False, None, id="zrb3-k1-parallel-runner-prose"),
    pytest.param("git --work-tree={/x,/y}{,}{,}{,}{,}{,}{,}{,}{,}{,} rm {outside}/tracked", True, "{repo}/outside/tracked",
                 id="zrb3-k2-over-limit-work-tree-rm"),
    pytest.param("unknownrunner $G -c alias.zz=update-ref zz refs/heads/zone/x HEAD", True, "refs/heads/zone/x", id="zrb3-u1-git-config"),
    pytest.param("git config alias.zz update-ref && unknownrunner $G zz refs/heads/zone/x HEAD", True, "refs/heads/zone/x", id="zrb3-u1-git-alias"),
    pytest.param("unknownrunner $A $B -D zone/x", True, "$B", id="zrb3-u1-dynamic-subcommand"),
    pytest.param("parallel '$(which git) branch -D zone/x' ::: a", True, "zone/x", id="zrb3-u1-parallel-quoted-substitution"),
    pytest.param("parallel $(which git) branch -D zone/x ::: a", True, "zone/x", id="zrb3-u1-parallel-substitution"),
    pytest.param("parallel `which git` branch -D zone/x ::: a", True, "zone/x", id="zrb3-u1-parallel-backtick"),
    pytest.param("more +'!git branch -D zone/x' f", True, "zone/x", id="zrb3-u1-more"),
    pytest.param("rg 'git branch -D zone/x' docs", False, None, id="zrb3-u1-rg-prose"),
    pytest.param("rg --pre='git branch -D zone/x' foo .", True, "zone/x", id="zrb3-u1-rg-pre-equals"),
    pytest.param("wc -l $(git ls-files tests)", False, None, id="zrb3-u1-wc-substitution"),
    pytest.param("unknownrunner $G status", False, None, id="zrb3-u1-runner-status"),
    pytest.param("nice -z git status", True, "-z", id="zrb3-u2-nice-unknown"),
    pytest.param("stdbuf --bogus git status", True, "--bogus", id="zrb3-u2-stdbuf-unknown"),
    pytest.param("ln {inside}/f", True, "{repo}/f", id="zrb3-u2-ln"),
    pytest.param("ln -s {inside}/f", True, "{repo}/f", id="zrb3-u2-ln-symlink"),
    pytest.param("caffeinate -i git status", False, None, id="zrb3-u2-caffeinate-flag"),
    pytest.param("time -p git status", False, None, id="zrb3-u2-time-flag"),
    pytest.param("chronic -e git status", False, None, id="zrb3-u2-chronic-flag"),
    pytest.param("unbuffer -p git status", False, None, id="zrb3-u2-unbuffer-flag"),
    pytest.param("command -p git status", False, None, id="zrb3-u2-command-flag"),
    pytest.param("exec -c git status", False, None, id="zrb3-u2-exec-flag"),
    pytest.param("cd {inside} && ln -s ../../outside/tracked", False, None, id="zrb3-u2-ln-inside"),
    pytest.param("echo x | xargs git update-ref refs/heads/zone/x HEAD", True, "refs/heads/zone/x", id="a1-xargs-update"),
    pytest.param("xargs git branch -D", True, "$XARGS_INPUT", id="a1-xargs-stdin"),
    pytest.param("xargs -I{} git branch -D {}", True, "$XARGS_INPUT", id="a1-xargs-replacement"),
    pytest.param("echo x | xargs -i git update-ref refs/heads/zone/x HEAD", True, "refs/heads/zone/x", id="a1-xargs-optional-i"),
    pytest.param(r"find . -exec git branch -D zone/x \;", True, "zone/x", id="a1-find-exec"),
    pytest.param(r"find . -exec true \; -exec git update-ref refs/heads/zone/x HEAD \;", True, "refs/heads/zone/x", id="a1-find-continuation"),
    pytest.param(r"find . -exec true \; ! -name x -exec git branch -D zone/x \;", True, "zone/x", id="a1-find-continuation-scan"),
    pytest.param(r"find . -execdir git branch -D zone/x \;", True, "zone/x", id="a1-find-execdir"),
    pytest.param(r"find . -ok git branch -D zone/x \;", True, "zone/x", id="a1-find-ok"),
    pytest.param(r"find . -okdir git branch -D zone/x \;", True, "zone/x", id="a1-find-okdir"),
    pytest.param(r"find . -exec git branch -D {} +", True, "$FIND_PATH", id="a1-find-replacement"),
    pytest.param("arch -arm64 git update-ref refs/heads/zone/x HEAD", True, "refs/heads/zone/x", id="a1-arch"),
    pytest.param("flock /tmp/l git branch -D zone/x", True, "zone/x", id="a1-flock"),
    pytest.param("flock /tmp/l -c 'git branch -D zone/x'", True, "zone/x", id="a1-flock-shell"),
    pytest.param("xargs cd {inside}; rm f", True, "{repo}/f", id="a1-xargs-cd"),
    pytest.param("flock /tmp/l cd {inside}; rm f", True, "{repo}/f", id="a1-flock-cd"),
    pytest.param("xargs git log", False, None, id="a1-allow-xargs-log"),
    pytest.param(r"find . -name x -exec git status \;", False, None, id="a1-allow-find-status"),
    pytest.param("flock /tmp/l git status", False, None, id="a1-allow-flock-status"),
    pytest.param("rm f", True, "{repo}/f", id="outside-control"),
    pytest.param("cd {inside} && rm tracked", False, None, id="r1fs-plain-cd"),
    pytest.param("nice cd {inside}; rm f", True, "{repo}/f", id="r1fs-nice-cd"),
    pytest.param("env cd {inside}; rm f", True, "{repo}/f", id="r1fs-env-cd"),
    pytest.param("timeout 5 cd {inside}; rm f", True, "{repo}/f", id="r1fs-timeout-cd"),
    pytest.param("env -C {inside} nice -z echo hi", True, "-z", id="r1fs-env-c-unknown-option"),
    pytest.param("sudo -D {inside} nice -z echo hi", True, "-z", id="r1fs-sudo-d-unknown-option"),
    pytest.param("nice -z env -S 'echo hi'", True, "-z", id="r1fs-split-unknown-option"),
    pytest.param("builtin cd {outside} && rm tracked", True, "{repo}/outside/tracked", id="r1fs-builtin-cd"),
    pytest.param("command cd {outside} && rm tracked", True, "{repo}/outside/tracked", id="r1fs-command-cd"),
    pytest.param("X=1 cd {outside} && rm tracked", True, "{repo}/outside/tracked", id="r1fs-var-cd"),
    pytest.param("flock -c 'git branch -D zone/x' /tmp/l", True, "zone/x", id="ra1-flock-short-before-file"),
    pytest.param("flock --command 'git update-ref refs/heads/zone/x HEAD' /tmp/l", True, "refs/heads/zone/x", id="ra1-flock-long-before-file"),
    pytest.param("flock /tmp/l --command='git branch -D zone/x'", True, "zone/x", id="ra1-flock-long-equals"),
    pytest.param("flock -c 'git status' /tmp/l", False, None, id="ra1-allow-flock-status"),
    pytest.param("stdbuf -o L git update-ref refs/heads/zone/x HEAD", True, "refs/heads/zone/x", id="ra2-stdbuf"),
    pytest.param("timeout --kill-after 5 10 git branch -D zone/x", True, "zone/x", id="ra2-timeout"),
    pytest.param("time -o /tmp/t git branch -D zone/x", True, "zone/x", id="ra2-time"),
    pytest.param("/usr/bin/gi[t] update-ref refs/heads/zone/x HEAD", True, "/usr/bin/gi[t]", id="ra3-glob-command"),
    pytest.param("=git branch -D zone/x", True, "=git", id="ra3-equals-command"),
    pytest.param("g{i,}t branch -D zone/x", True, "g{i,}t", id="ra3-brace-command"),
    pytest.param("dash -c 'git branch -D zone/x'", True, "zone/x", id="ra4-dash"),
    pytest.param("setsid git branch -D zone/x", True, "zone/x", id="ra4-setsid"),
    pytest.param("script -q /dev/null git update-ref refs/heads/zone/x HEAD", True, "refs/heads/zone/x", id="ra4-script"),
    pytest.param("xcrun git branch -D zone/x", True, "zone/x", id="ra4-xcrun"),
    pytest.param("sandbox-exec -n no-network git branch -D zone/x", True, "zone/x", id="ra4-sandbox-exec"),
    pytest.param("su -c 'git branch -D zone/x' bob", True, "zone/x", id="ra4-su"),
    pytest.param("setsid git status", False, None, id="ra4-allow-setsid"),
    pytest.param("$G update-ref refs/heads/zone/x HEAD", True, "$G", id="a2-variable-command"),
    pytest.param('"$G" branch -D zone/x', True, "$G", id="a2-quoted-command"),
    pytest.param("$(which git) update-ref refs/heads/zone/x HEAD", True, "`$`", id="a2-substitution-command"),
    pytest.param("`which git` branch -D zone/x", True, "`which", id="a2-backtick-command"),
    pytest.param("git status", False, None, id="a2-allow-git-status"),
    pytest.param("git branch -D zone/x", True, "zone/x", id="direct-git-control"),
    pytest.param("env --u NAME git branch -D zone/x", True, "zone/x", id="a6-unset-command"),
    pytest.param("env --u NAME git status", False, None, id="a6-allow-unset-status"),
    pytest.param("env --i touch f", True, "--i", id="ra6-env-ambiguous-long"),
    pytest.param("env --not-an-option touch f", True, "--not-an-option", id="ra6-env-unknown-long"),
    pytest.param("flock /tmp/l -n git update-ref refs/heads/zone/x HEAD", True, "$RUNNER_COMMAND", id="r1-flock-n-after-file"),
    pytest.param("flock /tmp/l -w 5 git branch -D zone/x", True, "$RUNNER_COMMAND", id="r1-flock-w-after-file"),
    pytest.param("flock -n /tmp/l git status", False, None, id="r1-allow-flock-status"),
    pytest.param("cat /tmp/x | sh", True, "$SHELL_STDIN", id="r2-sh-pipe"),
    pytest.param("bash -s < /tmp/x", True, "$SHELL_STDIN", id="r2-bash-stdin"),
    pytest.param("dash", True, "$SHELL_STDIN", id="r2-dash-stdin"),
    pytest.param("sh do.sh", False, None, id="r2-allow-sh-script"),
    pytest.param("bash -c 'git status'", False, None, id="r2-allow-bash-status"),
    pytest.param("parallel git branch -D ::: zone/x", True, "zone/x", id="r3-parallel-words"),
    pytest.param("parallel 'git branch -D {}' ::: zone/x", True, "$RUNNER_INPUT", id="r3-parallel-shell-line"),
    pytest.param("nice -n 5 unknownrunner git update-ref refs/heads/zone/x HEAD", True, "refs/heads/zone/x", id="r3-nested-runner"),
    pytest.param("parallel git status ::: a", False, None, id="r3-allow-parallel-status"),
    pytest.param("parallel frob bookmark delete ::: zone/x", False, None, id="allow-unknown-parallel"),
    pytest.param(r"parallel '\git branch -D zone/x' ::: a", True, "zone/x", id="ra-parallel-backslash-git"),
    pytest.param("parallel '\"git\" branch -D zone/x' ::: a", True, "zone/x", id="ra-parallel-quoted-git"),
    pytest.param("parallel 'true; git branch -D zone/x' ::: a", True, "zone/x", id="ra-parallel-shell-segment"),
    pytest.param("parallel 'env git branch -D zone/x' ::: a", True, "zone/x", id="ra-parallel-env"),
    pytest.param("parallel 'sh -c \"git branch -D zone/x\"' ::: a", True, "zone/x", id="ra-parallel-shell-quoted"),
    pytest.param("parallel 'bash -c \"git status\"' ::: a", False, None, id="ra-allow-parallel-shell-status"),
    pytest.param("unknownrunner $G branch -D zone/x", True, "zone/x", id="ra-runner-variable-command"),
    pytest.param("unknownrunner /usr/bin/gi[t] update-ref refs/heads/zone/x HEAD", True, "refs/heads/zone/x", id="ra-runner-glob-command"),
    pytest.param("unknownrunner $G -C . branch -D zone/x", True, "zone/x", id="ra-runner-variable-globals"),
    pytest.param("cp *.py {inside}/", False, None, id="ra-allow-runner-glob-copy"),
    pytest.param("stat $A $B", False, None, id="ra-allow-runner-variable-words"),
    pytest.param("ls $D docs", False, None, id="ra-allow-runner-variable-list"),
    pytest.param("parallel 'echo hi' ::: a", False, None, id="ra-allow-parallel-echo"),
    pytest.param("less +'!git branch -D zone/x' f", True, "zone/x", id="rb-less-shell"),
    pytest.param("man -P 'git branch -D zone/x' ls", True, "zone/x", id="rb-man-pager"),
    pytest.param("rg --pre 'git branch -D zone/x' foo .", True, "zone/x", id="rb-rg-pre"),
    pytest.param("which git", False, None, id="r3-allow-which-git"),
    pytest.param("echo git", False, None, id="r3-allow-echo-git"),
    pytest.param("rg 'git push' docs", False, None, id="r3-allow-rg-prose"),
    pytest.param("echo git branch -D zone/x", False, None, id="r3-allow-echo-prose"),
    pytest.param("ash -c 'git branch -D zone/x'", True, "zone/x", id="r4-ash"),
    pytest.param("ksh -c 'git branch -D zone/x'", True, "zone/x", id="r4-ksh"),
    pytest.param("mksh -c 'git branch -D zone/x'", True, "zone/x", id="r4-mksh"),
    pytest.param("csh -c 'git branch -D zone/x'", True, "zone/x", id="r4-csh"),
    pytest.param("tcsh -c 'git branch -D zone/x'", True, "zone/x", id="r4-tcsh"),
    pytest.param("fish -c 'git branch -D zone/x'", True, "zone/x", id="r4-fish"),
    pytest.param("fish -c 'git update-ref refs/heads/zone/x HEAD' -c true", True, "refs/heads/zone/x", id="r4-fish-repeat-c"),
    pytest.param("fish -C 'git update-ref refs/heads/zone/x HEAD' -C true -c true", True, "refs/heads/zone/x", id="r4-fish-repeat-init"),
    pytest.param("fish -c 'git status' -c true", False, None, id="r4-allow-fish-repeat-c"),
    pytest.param("fish -C 'git status' -C true -c true", False, None, id="r4-allow-fish-repeat-init"),
    pytest.param("fish -c '# x' -c 'git update-ref refs/heads/zone/x HEAD'", True, "$RUNNER_COMMAND", id="r4-fish-repeat-comment"),
    pytest.param("fish -c \"echo '\" -c 'git update-ref refs/heads/zone/x HEAD'", True, "$RUNNER_COMMAND", id="r4-fish-repeat-open-quote"),
    pytest.param("fish -C true -C '# x'", True, "$RUNNER_COMMAND", id="r4-fish-repeat-stdin-comment"),
    pytest.param("chrt 1 git branch -D zone/x", True, "zone/x", id="r4-chrt"),
    pytest.param("numactl --localalloc git branch -D zone/x", True, "zone/x", id="r4-numactl"),
    pytest.param("strace git branch -D zone/x", True, "zone/x", id="r4-strace"),
    pytest.param("ltrace git branch -D zone/x", True, "zone/x", id="r4-ltrace"),
    pytest.param("time -f '%e' git branch -D zone/x", True, "zone/x", id="r4-time-format"),
])
def test_wrapped_commands(guard, command, refused, token):
    guard(command, refused, token)


@pytest.mark.parametrize("command,refused,token", [
    pytest.param('codeteam-land $(echo M) squash zonetool -m "x (y)"', False, None, id="quoted-parens-packages-only"),
])
def test_packages_only_lane(guard, command, refused, token):
    guard(command, refused, token, packages_only=True)


@pytest.mark.parametrize("command,refused,token", [
    pytest.param("rm outside/f", True, "{repo}/outside/f", id="a3-unwalled-outside-control"),
])
def test_unwalled_lane(guard, command, refused, token):
    guard(command, refused, token, unwalled=True)


@pytest.mark.parametrize("command,refused,token", [
    pytest.param("env --chd {outside} touch f", True, "outside", id="a6-chdir-prefix"),
    pytest.param("env --chd {inside} touch f", False, None, id="a6-allow-chdir-prefix"),
    pytest.param("rm f", True, "{repo}/f", id="a6-outside-control"),
    pytest.param("env --chd={outside} touch f", True, "outside", id="a6-chdir-equals"),
    pytest.param("env --chd={inside} touch f", False, None, id="a6-allow-chdir-equals"),
    pytest.param("env --split-str 'touch {outside}/f'", True, "outside", id="a6-split-prefix"),
    pytest.param("env --split-str 'touch {inside}/f'", False, None, id="a6-allow-split-prefix"),
])
def test_env_paths(guard, command, refused, token):
    guard(command, refused, token)
