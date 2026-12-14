"""Process-level contract of the detached backup program against a private git and sweep executable."""
import subprocess

import pytest
from dan.program.mirror import PUSH_THEN_SWEEP
from dan.team.constants import CT_HOME

from conftest import integration_module

pytestmark = [integration_module, pytest.mark.program]


def fake_tools(tmp_path, push_rc):
    """A git and a v1 that write their arguments to calls.txt; the git push answers push_rc, and 1 for any push naming
    "refused" (a ref the repo's pre-push hook turns down: the hook fails the whole push). git rev-parse answers
    quietly: no branch for a ref naming "gone", one for any other."""
    calls, tools = tmp_path / "calls.txt", tmp_path / "tools"
    tools.mkdir()
    for name, rc in (("git", push_rc), ("codeteam", 0)):
        verify = ('if [ "$3" = rev-parse ]; then case "$*" in *gone*) exit 1;; esac; exit 0; fi\n'
                  f'case "$*" in *refused*) echo "{name} $*" >> "{calls}"; exit 1;; esac\n') if name == "git" else ""
        (tools / name).write_text(f'#!/bin/sh\n{verify}echo "{name} $*" >> "{calls}"\nexit {rc}\n')
        (tools / name).chmod(0o755)
    return calls, tools


def run_job(tools, *refspecs, manifest="/m.toml", remote="origin", out=None):
    assert (CT_HOME / "bin" / "codeteam").is_file()
    env = {"PATH": f"{tools}:/usr/bin:/bin", "CT_REPO": "/r", "CT_V1": str(tools / "codeteam"),
           "CT_MANIFEST": manifest, "CT_REMOTE": remote}
    return subprocess.run(["/bin/sh", "-c", PUSH_THEN_SWEEP, "backup", *refspecs], env=env,
                          stdout=out).returncode


def _the_sweep_runs_after_the_push_whatever_the_push_answered(tmp_path):
    calls, tools = fake_tools(tmp_path, push_rc=1)
    assert run_job(tools, "refs/heads/a:refs/heads/a") == 0
    assert calls.read_text().splitlines() == ["git -C /r push --force origin refs/heads/a:refs/heads/a",
                                              "codeteam sweep-branches /m.toml"]


def _with_no_refspecs_the_job_only_sweeps(tmp_path):
    calls, tools = fake_tools(tmp_path, push_rc=0)
    assert run_job(tools) == 0
    assert calls.read_text().splitlines() == ["codeteam sweep-branches /m.toml"]


def _with_no_manifest_the_job_only_pushes(tmp_path):
    calls, tools = fake_tools(tmp_path, push_rc=0)
    assert run_job(tools, "refs/heads/a:refs/heads/a", manifest="") == 0
    assert calls.read_text().splitlines() == ["git -C /r push --force origin refs/heads/a:refs/heads/a"]


def _a_branch_gone_since_the_list_is_left_out_of_the_push(tmp_path):
    """moot, 2026-11-14 06:04: a landing deleted docs-stamp-5218f2eb2d between the list and the push, and git refused
    the whole push (src refspec does not match any), so none of the 98 branches went."""
    calls, tools = fake_tools(tmp_path, push_rc=0)
    assert run_job(tools, "refs/heads/a:refs/heads/a", "refs/heads/gone:refs/heads/gone", "refs/heads/b:refs/heads/b") == 0
    assert calls.read_text().splitlines() == [
        "git -C /r push --force origin refs/heads/a:refs/heads/a refs/heads/b:refs/heads/b",
        "codeteam sweep-branches /m.toml"]


def _when_every_branch_is_gone_only_the_sweep_runs(tmp_path):
    calls, tools = fake_tools(tmp_path, push_rc=0)
    assert run_job(tools, "refs/heads/gone:refs/heads/gone") == 0
    assert calls.read_text().splitlines() == ["codeteam sweep-branches /m.toml"]


def _a_refused_branch_holds_back_only_itself(tmp_path):
    """moot, 2026-11-16 09:05-13:05: its pre-push hook (R-154) refused wo/orc/ce-zone-test-one-twins, which fails the
    whole push, and five hourly backups of about 99 branches went nowhere (D530)."""
    calls, tools = fake_tools(tmp_path, push_rc=0)
    log = tmp_path / "backup.log"
    with log.open("w") as out:
        assert run_job(tools, "refs/heads/a:refs/heads/a", "refs/heads/refused:refs/heads/refused",
                       "refs/heads/b:refs/heads/b", remote="mirror", out=out) == 0
    assert calls.read_text().splitlines() == [
        "git -C /r push --force mirror refs/heads/a:refs/heads/a refs/heads/refused:refs/heads/refused "
        "refs/heads/b:refs/heads/b",
        "git -C /r push --force mirror refs/heads/a:refs/heads/a",
        "git -C /r push --force mirror refs/heads/refused:refs/heads/refused",
        "git -C /r push --force mirror refs/heads/b:refs/heads/b",
        "codeteam sweep-branches /m.toml"]
    assert log.read_text().splitlines() == ["backup: the push of 3 branches failed; pushing each on its own",
                                            "backup: not pushed: refs/heads/refused"]


def _a_whole_push_that_goes_is_not_repeated_branch_by_branch(tmp_path):
    calls, tools = fake_tools(tmp_path, push_rc=0)
    assert run_job(tools, "refs/heads/a:refs/heads/a", "refs/heads/b:refs/heads/b") == 0
    assert calls.read_text().splitlines() == [
        "git -C /r push --force origin refs/heads/a:refs/heads/a refs/heads/b:refs/heads/b",
        "codeteam sweep-branches /m.toml"]


@pytest.mark.parametrize("scenario", [
    _the_sweep_runs_after_the_push_whatever_the_push_answered,
    _with_no_refspecs_the_job_only_sweeps,
    _with_no_manifest_the_job_only_pushes,
    _a_branch_gone_since_the_list_is_left_out_of_the_push,
    _when_every_branch_is_gone_only_the_sweep_runs,
    _a_refused_branch_holds_back_only_itself,
    _a_whole_push_that_goes_is_not_repeated_branch_by_branch,
])
def test_mirror_job(tmp_path, scenario):
    scenario(tmp_path)
