#!/opt/homebrew/bin/python3 -u
"""harness-guard: a team's own codeteam-land calls are never read as writes to the harness, even when a finding's
text quotes code with >, ; or | (moot #3838, 2026-11-11); real writes to the harness are still refused. The hook
runs as Claude Code runs it: a subprocess fed the tool call on stdin. Nothing outside a temp folder is written."""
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


def decide(command):
    """Join the hook's real stdin/JSON/exit interface to an independent copied team."""
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as folder:
        d = Path(folder) / "fixture"
        shutil.copytree(SEED_ROOT, d)
        home = d / "codeteam"
        manifest = home / "teams" / "moot.toml"
        # Absolute team paths belong to the case, never the shared seed.
        manifest.write_text(f'product = "moot"\nworktree_root = "{d / "team-moot"}"\n')
        cmd = command.replace("{CT}", str(home)).replace("{M}", str(manifest))
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
        env.update(HOME=str(d / "home"), CODETEAM_MANIFEST=str(manifest), CODETEAM_HOME=str(home))
        r = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(
            {"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(d)}), capture_output=True, text=True,
            env=env, timeout=30)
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
