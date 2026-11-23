"""Whether a CODETEAM_RIT_SELECTOR picks any case a bash runner's check() and step() lines name.

Run as `picks_a_case.py SELECTOR RUNNER_PATH`: exit 0 when it picks a case, 1 when it picks none, 2 when no decision
was made (the runner cannot be read or decoded, a helper module cannot be imported, or reading its names fails; the
reason on stderr). Only 1 lets cases_start.sh skip a run. On exit 0 it prints how many names the selector picks, a
name repeated across calls of its function counted once per call, when every picked name is known; otherwise
nothing, since a count it cannot trust would end the run before a picked case. The helpers are imported when the
decision is made, so a missing one is caught there; a SyntaxError in this file itself is not caught, and Python exits 1
then."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))


def picks_a_case(selector: str, runner_text: str) -> bool:
    """True when picks.py's rule picks one of the runner's case names, or when a name cannot be read from the text:
    a case that might be picked is never skipped."""
    return bool(_picked(selector, runner_text))


def _picked(selector: str, runner_text: str) -> list[str | None]:
    """The names picks_a_case's rule keeps, unknown ones (None) included, one entry for each name check_names lists
    that the rule keeps, repeats included."""
    from check_names import check_names
    from picks import picks
    return [name for name in check_names(runner_text) if name is None or picks(selector, name)]


if __name__ == "__main__":
    try:
        picked = _picked(sys.argv[1], Path(sys.argv[2]).read_text())
    except OSError as error:
        print(f"picks_a_case.py: cannot read the runner: {error}", file=sys.stderr)
        sys.exit(2)
    except Exception as error:
        print(f"picks_a_case.py: {error!r}", file=sys.stderr)
        sys.exit(2)
    if picked and None not in picked:
        print(len(picked))
    sys.exit(0 if picked else 1)
