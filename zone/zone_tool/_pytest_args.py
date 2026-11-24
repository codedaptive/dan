"""The runs, children's environment and extra pytest words test-one takes from PYTEST_ARGS."""
import shlex
from collections.abc import Mapping


def _pytest_args(runs: list[tuple[str, str]], environ: Mapping[str, str]) \
        -> tuple[list[tuple[str, str]], Mapping[str, str], list[str]]:
    """With PYTEST_ARGS's shlex words non-empty: only the pytest ("py") runs, `environ` without PYTEST_ARGS (so a
    script test's own pytest never sees the filter), and the words, which the caller appends to the pytest command.
    The "script" and "sh" runs are left out, after one line counting them, since a filter names pytest tests and a
    script would run whole. Blank or unset: `runs` and `environ` as given, and no words."""
    words = shlex.split(environ.get("PYTEST_ARGS", ""))
    if not words:
        return runs, environ, []
    kept = [run for run in runs if run[0] == "py"]
    if len(kept) < len(runs):
        print(f"skipped {len(runs) - len(kept)} script(s): PYTEST_ARGS filters pytest tests only")
    return kept, {k: v for k, v in environ.items() if k != "PYTEST_ARGS"}, words
