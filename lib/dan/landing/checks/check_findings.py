from dan.landing.checks.could_not_run import CouldNotRun
from dan.landing.checks.holds_rule_error import holds_rule_error
from dan.ports.landing_review import TextResult

CLEAN, QUALITY, SECURITY_ONLY, COVERS_NOTHING = 0, 1, 4, 6


def check_findings(report: dict, r: TextResult) -> None:
    """Raise CouldNotRun when the findings contradict cctao's exit."""
    if r.returncode == CLEAN:
        findings = report.get("findings")
        if isinstance(findings, list) and any(isinstance(f, dict) and f.get("severity") == "error" for f in findings):
            raise CouldNotRun("cctao exited 0 but its report holds an error finding", r.stderr, r.stdout)
        return
    if r.returncode == COVERS_NOTHING:
        covers_nothing = report.get("covers_nothing")
        if not (isinstance(covers_nothing, list) and covers_nothing):
            raise CouldNotRun("cctao exited 6 but its report lists no rule in covers_nothing", r.stderr, r.stdout)
    quality_error = holds_rule_error(report)
    if r.returncode == QUALITY and not quality_error:
        raise CouldNotRun("cctao exited 1 but its report holds no quality error", r.stderr, r.stdout)
    if r.returncode in (SECURITY_ONLY, COVERS_NOTHING) and quality_error:
        raise CouldNotRun(f"cctao exited {r.returncode} but its report holds a quality error", r.stderr, r.stdout)
