"""Exercise selector wiring through the real shell suite."""
import pytest


@pytest.mark.parametrize(
    "selector", ["zzz_nomatch_", "rit_"], ids=["no-match", "landing-rit-selector"]
)
def test_real_run_sh_selector_picking_no_case_exits_before_setup(run_with_selector, selector):
    """A selector picking no case exits before the shell suite's setup."""
    result = run_with_selector(selector)

    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines() == [
        f"run.sh: CODETEAM_RIT_SELECTOR={selector} picks no case; nothing ran",
        "== 0 passed, 0 failed",
    ]
