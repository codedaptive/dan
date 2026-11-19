#!/opt/homebrew/bin/python3 -u
"""harness-guard: distinguish use of the harness from writes to it, including writes from different folders.
A team's own codeteam-land calls are not writes even when a finding quotes code with >, ; or | (moot #3838,
2026-11-11). The hook runs as Claude Code runs it: a subprocess fed the tool call on stdin. Nothing outside a temp
folder is written."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / "share" / "claude-hooks" / "harness-guard.py"
SEED = tempfile.TemporaryDirectory(prefix="harness-guard-seed-", dir=ROOT)
SEED_ROOT = Path(SEED.name) / "seed"
(SEED_ROOT / "codeteam" / "teams").mkdir(parents=True)
(SEED_ROOT / "home").mkdir()
(SEED_ROOT / "team-moot").mkdir()


def decide(command, cwd=None):
    """Return the hook decision for a Bash command and cwd in an independent copied moot team.

    {CT}, {OUT}, and {M} name the harness home, outside folder, and manifest in the command and cwd.
    The cwd defaults to the case's fixture folder. The hook runs through its real stdin/JSON/exit interface.
    """
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as folder:
        d = Path(folder) / "fixture"
        shutil.copytree(SEED_ROOT, d)
        home = d / "codeteam"
        outside = d / "outside"
        outside.mkdir()
        manifest = home / "teams" / "moot.toml"
        # Absolute team paths belong to the case, never the shared seed.
        manifest.write_text(f'product = "moot"\nworktree_root = "{d / "team-moot"}"\n')
        def expand(value):
            return value.replace("{CT}", str(home)).replace("{OUT}", str(outside)).replace("{M}", str(manifest))
        cmd = expand(command)
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
        env.update(HOME=str(d / "home"), CODETEAM_MANIFEST=str(manifest), CODETEAM_HOME=str(home))
        r = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(
            {"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": expand(cwd) if cwd else str(d)}),
            capture_output=True, text=True, env=env, timeout=30)
    assert r.returncode == 0, r.stderr
    return "deny" if '"deny"' in r.stdout else "allow"


def test_a_finding_quoting_a_comparison_is_allowed():
    assert decide('{CT}/bin/codeteam-land {M} finding f --what "drop_seq > hook_seq is never checked"') == "allow"


def test_a_finding_quoting_separators_is_allowed():
    assert decide("{CT}/bin/codeteam-land {M} finding f --what 'a > b; rm x | tee y && z'") == "allow"


def test_reviewed_is_allowed():
    assert decide("{CT}/bin/codeteam-land {M} reviewed agent-a6fe02e0c938d7f8a") == "allow"


def test_a_redirect_into_the_harness_is_refused():
    assert decide("echo x > {CT}/bin/codeteam-land") == "deny"


def test_a_write_chained_after_codeteam_land_is_refused():
    assert decide("{CT}/bin/codeteam-land {M} queue; rm {CT}/teams/moot.toml") == "deny"


def test_a_redirect_after_2_and_1_on_codeteam_land_is_refused():
    assert decide("{CT}/bin/codeteam-land {M} queue 2>&1 > {CT}/teams/out.txt") == "deny"


def test_a_hash_inside_a_word_hides_no_later_write():
    assert decide("{CT}/bin/codeteam-land {M} finding x#y; rm {CT}/teams/moot.toml") == "deny"


def test_unbalanced_quotes_fall_back_to_the_old_split_and_still_refuse():
    assert decide('echo "x > {CT}/teams/moot.toml') == "deny"


def test_running_a_program_kept_in_the_harness_is_not_a_write_to_it():
    """aimodel #4644: `~/.local/bin/uv pip install --python <venv>/bin/python pkg` writes only into the venv; the
    program's own path is what runs, not what is written."""
    assert decide("{CT}/bin/uv pip install --python venv/bin/python pkg") == "allow"
    assert decide("PIP_NO_INPUT=1 {CT}/bin/uv pip install --python venv/bin/python pkg") == "allow"


def test_a_program_kept_in_the_harness_that_names_a_harness_path_to_write_is_refused():
    assert decide("{CT}/bin/uv pip install --target {CT}/lib pkg") == "deny"
    assert decide("{CT}/bin/uv pip list > {CT}/teams/out.txt") == "deny"


def test_git_merge_with_outside_c_from_inside_harness_is_allowed():
    assert decide("git -C {OUT} merge --no-edit x", cwd="{CT}") == "allow"


def test_git_commit_with_outside_c_from_inside_harness_is_allowed():
    assert decide("git -C {OUT} commit -m x", cwd="{CT}") == "allow"


def test_git_commit_after_cd_outside_from_inside_harness_is_allowed():
    assert decide("cd {OUT} && git commit -m x", cwd="{CT}") == "allow"


def test_git_commit_in_session_harness_cwd_is_refused():
    assert decide("git commit -m x", cwd="{CT}") == "deny"


def test_git_commit_with_c_inside_harness_is_refused():
    assert decide("git -C {CT}/sub commit -m x", cwd="{CT}") == "deny"


def test_git_commit_after_cd_into_harness_from_outside_is_refused():
    assert decide("cd {CT} && git commit -m x", cwd="{OUT}") == "deny"


def test_git_commit_with_repeated_c_naming_harness_then_outside_is_refused():
    assert decide("git -C {CT} -C {OUT} commit -m x", cwd="{CT}") == "deny"


def test_git_commit_with_repeated_c_ending_inside_harness_is_refused():
    assert decide("git -C {OUT} -C {CT}/sub commit -m x", cwd="{OUT}") == "deny"


def test_git_commit_with_relative_second_c_into_harness_is_refused():
    """From the temp root, `../codeteam` is outside the harness; only resolved against the first -C is it the harness."""
    assert decide("git -C {OUT} -C ../codeteam commit -m x") == "deny"


def test_git_commit_after_bare_cd_from_harness_is_allowed():
    assert decide("cd && git commit -m x", cwd="{CT}") == "allow"


def test_git_commit_after_cd_dash_from_harness_is_refused():
    assert decide("cd - && git commit -m x", cwd="{CT}") == "deny"


def test_relative_harness_path_after_cd_outside_is_refused():
    assert decide("cd {OUT} && rm ../codeteam/teams/moot.toml") == "deny"


def test_relative_harness_path_from_outside_cwd_is_refused():
    assert decide("rm ../codeteam/teams/moot.toml", cwd="{OUT}") == "deny"


def test_relative_outside_path_after_cd_outside_is_allowed():
    assert decide("cd {OUT} && rm ../outside/x", cwd="{CT}") == "allow"


def test_git_commit_after_cd_with_only_options_from_harness_is_allowed():
    assert decide("cd -P && git commit -m x", cwd="{CT}") == "allow"


def test_cd_harness_or_cd_outside_keeps_harness_for_commit():
    assert decide("cd {CT} || cd {OUT}; git commit -m x") == "deny"


def test_cd_outside_or_cd_harness_keeps_outside_for_commit():
    assert decide("cd {OUT} || cd {CT}; git commit -m x", cwd="{CT}") == "allow"


def test_cd_outside_or_commit_judges_commit_from_harness():
    assert decide("cd {OUT} || git commit -m x", cwd="{CT}") == "deny"


def test_cd_outside_or_pipeline_judges_commit_from_harness():
    assert decide("cd {OUT} || true | git commit -m x", cwd="{CT}") == "deny"


def test_cd_harness_or_commit_judges_commit_from_outside():
    assert decide("cd {CT} || git commit -m x") == "allow"


def test_cd_in_pipeline_does_not_move_commit_outside():
    assert decide("cd {OUT} | git commit -m x", cwd="{CT}") == "deny"


def test_background_cd_does_not_move_commit_outside():
    assert decide("cd {OUT} & git commit -m x", cwd="{CT}") == "deny"


def test_background_and_list_does_not_move_commit_outside():
    assert decide("cd {OUT} && true & git commit -m x", cwd="{CT}") == "deny"


def test_cd_harness_with_fd_duplication_refuses_commit():
    assert decide("cd {CT} 2>&1 && git commit -m x") == "deny"


def test_cd_outside_with_fd_duplication_allows_commit():
    assert decide("cd {OUT} 2>&1 && git commit -m x", cwd="{CT}") == "allow"


def test_cd_harness_with_write_redirect_refuses_commit():
    assert decide("cd {CT} >/dev/null && git commit -m x") == "deny"


def test_clobber_redirect_into_harness_is_refused():
    assert decide("echo x >| {CT}/teams/out.txt") == "deny"


def test_tool_combined_redirect_into_harness_is_refused():
    assert decide("{CT}/bin/codeteam-land {M} queue &> {CT}/teams/out.txt") == "deny"


def test_tool_fd_duplication_and_pipe_without_write_is_allowed():
    assert decide("{CT}/bin/codeteam-land {M} queue 2>&1 | tail -3") == "allow"


def test_background_cd_then_spaced_redirect_keeps_harness_cwd():
    assert decide("cd {OUT} & >/dev/null && git commit -m x", cwd="{CT}") == "deny"


if __name__ == "__main__":
    import inspect
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                print(f"  PASS {name}")
            except Exception as ex:          # report every case, then fail once
                failed += 1
                print(f"  FAIL {name}: {type(ex).__name__}: {ex}")
    print("all passed" if not failed else f"{failed} failed")
    raise SystemExit(1 if failed else 0)
