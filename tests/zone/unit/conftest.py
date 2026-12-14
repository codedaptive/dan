import pytest


@pytest.fixture
def runner(zone_ports):
    import itertools

    from dan.model.process import Result
    from dan.testing.zone import Checkout, QueueRunner

    p = zone_ports
    p.cwd = p.cwd / "team-x/repo"
    p.git.init(str(p.cwd))
    p.env = dict(CODETEAM_SESSION="S1", PATH="/bin", ZONE_CHECK="0", CODETEAM_BUILDQ_LAUNCH="kick",
                 CODETEAM_BUILDQ_TICK="0.2", CODETEAM_BUILDQ_START_WAIT="1", CODETEAM_BUILDQ_STALE="60")
    tokens = itertools.count()
    p.nonce = lambda size: f"{next(tokens):0{2 * size}x}"
    p.proc.programs["true"] = lambda call: (0, Result(0))
    p.proc.programs["false"] = lambda call: (0, Result(1))
    p.proc.programs["tmutil"] = lambda call: pytest.fail("queue invoked tmutil")
    return QueueRunner(Checkout(p, {"pkg/Package.swift": "", "NOTES.md": "a"}))


@pytest.fixture
def fake_team_template(zone_ports):
    from dan.testing.receipt_team import ReceiptTeam
    return ReceiptTeam(zone_ports)
