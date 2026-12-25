from .director_report import director_report


def say_report(ports, team, a, text: str) -> None:
    """Save the Director's report and print its path; a failed save ends the command."""
    try:
        ports.out(str(director_report(team, a, ports.env, text)))
    except OSError as exc:
        raise SystemExit(f"Cannot save Director report: {exc}") from exc
