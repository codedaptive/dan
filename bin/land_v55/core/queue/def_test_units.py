# def_test_units: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Named def_test_units, not test_units: zone-tool runs pytest over any folder holding a test_*.py
# file, and would collect this file as tests.

def test_units(team: Team, rec: dict, zone: str | None = None, files: Iterable[str] = ()) -> None:
    """The units of zone (default the record's own) in rec's tree; the results are saved in rec, whose zone stays
    its own. A set tests each member's zone in the first member's tree (Orc-Moot #4053, D382: a copy of the first
    record carrying another member's zone was saved over the first one's record). files: what the landing changed,
    for the packages below a plain owned folder (D460, D527); each caller passes them."""
    zone = zone or rec["zone"]
    if not stage2_steps(team, rec, zone_tests(team, rec["tree"], zone, "land", files=files), "unit", zone=zone):
        sys.exit(GATE)
