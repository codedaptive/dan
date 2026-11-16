"""Whether a CODETEAM_RIT_SELECTOR picks any case a bash runner's check() lines name.

Run as `picks_a_case.py SELECTOR RUNNER_PATH`: exit 0 when it picks a case, 1 when it picks none, 2 when no decision
was made (the runner cannot be read or decoded, or reading its names fails; the reason on stderr). Only 1 lets
cases_start.sh skip a run. A failure to import check_names.py or picks.py is not caught: Python exits 1 then."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_names import check_names  # noqa: E402
from picks import picks  # noqa: E402


def picks_a_case(selector: str, runner_text: str) -> bool:
    """True when picks.py's rule picks one of the runner's case names, or when a name cannot be read from the text:
    a case that might be picked is never skipped."""
    return any(name is None or picks(selector, name) for name in check_names(runner_text))


if __name__ == "__main__":
    try:
        picked = picks_a_case(sys.argv[1], Path(sys.argv[2]).read_text())
    except OSError as error:
        print(f"picks_a_case.py: cannot read the runner: {error}", file=sys.stderr)
        sys.exit(2)
    except Exception as error:
        print(f"picks_a_case.py: {error!r}", file=sys.stderr)
        sys.exit(2)
    sys.exit(0 if picked else 1)
